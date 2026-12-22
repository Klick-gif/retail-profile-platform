import math
from collections import defaultdict
from datetime import date

from services.storage import now


def wilson(success, total):
    if total == 0:
        return None
    z, p = 1.96, success / total
    center = (p + z*z/(2*total)) / (1 + z*z/total)
    margin = z * math.sqrt(p*(1-p)/total + z*z/(4*total*total)) / (1 + z*z/total)
    return [round(max(0, center - margin), 4), round(min(1, center + margin), 4)]


class AnalysisService:
    def __init__(self, marketing, store):
        self.marketing, self.store = marketing, store

    def save_measurements(self, cid, values, mode='real'):
        c = self.marketing.campaign(cid)
        baseline_start, baseline_end = date.fromisoformat(values['baseline_start']), date.fromisoformat(values['baseline_end'])
        observation_start, observation_end = date.fromisoformat(values['observation_start']), date.fromisoformat(values['observation_end'])
        if not baseline_start <= baseline_end < observation_start <= observation_end:
            raise ValueError('前测与后测窗口必须各自有效且不重叠，前测在先')
        if (baseline_end - baseline_start).days != (observation_end - observation_start).days:
            raise ValueError('前测与后测需要相同天数的观察窗口')
        if observation_end >= date.today():
            raise ValueError('后测窗口必须已完整结束，结束日期应早于今天')
        rows = values['rows']
        if len({r['one_id'] for r in rows}) != len(rows) or {r['one_id'] for r in rows} != set(c['assignments']):
            raise ValueError('前后测需覆盖活动全部固定分组用户，不能重复或选择性遗漏用户；缺失指标填null')
        for row in rows:
            for phase in ('before', 'after'):
                if row.get('amount_' + phase) and row.get('orders_' + phase) == 0:
                    raise ValueError('零订单的消费金额应为零或未知')
        self.store.write(f'state/measurements_{cid}_{mode}.json', {**values, 'recorded_at': now()})
        self.store.log('measurements', f'活动 {cid} 保存{mode}同窗口前后测')
        return {'users': len(rows), 'mode': mode, 'window_days': (observation_end-observation_start).days+1}

    def pre_post(self, cid, mode, events):
        measurement = self.store.read(f'state/measurements_{cid}_{mode}.json')
        if not measurement:
            return None
        c = self.marketing.campaign(cid)
        result = {'baseline': [measurement['baseline_start'], measurement['baseline_end']],
                  'observation': [measurement['observation_start'], measurement['observation_end']],
                  'retention_definition': measurement['retention_definition'], 'variants': [],
                  'note': '前后变化为描述性比较；各指标仅比较前后均有记录的同一用户子集，不替代随机A/B组间推断。留存null代表不满足完整随访条件。'}
        for variant in ('A', 'B'):
            rows = [r for r in measurement['rows'] if c['assignments'][r['one_id']] == variant]
            group = {'variant': variant}
            for field, label in [('active', 'active_rate'), ('retained', 'retention_rate'), ('nps', 'nps')]:
                paired = [r for r in rows if r.get(field+'_before') is not None and r.get(field+'_after') is not None]
                for phase in ('before', 'after'):
                    values = [r[field+'_'+phase] for r in paired]
                    value = (100*(sum(v >= 9 for v in values)-sum(v <= 6 for v in values))/len(values) if field == 'nps' else sum(values)/len(values)) if values else None
                    group[label+'_'+phase] = round(value, 4) if value is not None else None
                group[label+'_cohort'] = len(paired)
                group[label+'_lift'] = round(group[label+'_after']-group[label+'_before'], 4) if paired else None
            paired_orders = [r for r in rows if r.get('orders_before') is not None and r.get('orders_after') is not None]
            paired_amount = [r for r in paired_orders if r.get('amount_before') is not None and r.get('amount_after') is not None]
            for phase in ('before', 'after'):
                buyers = sum(r['orders_'+phase] > 0 for r in paired_orders)
                repeat = sum(r['orders_'+phase] >= 2 for r in paired_orders)
                group['repeat_rate_'+phase] = round(repeat/buyers, 4) if buyers else None
                order_count = sum(r['orders_'+phase] for r in paired_amount)
                group['avg_order_amount_'+phase] = round(sum(r['amount_'+phase] for r in paired_amount)/order_count, 2) if order_count else None
            for key in ('repeat_rate', 'avg_order_amount'):
                before, after = group[key+'_before'], group[key+'_after']
                group[key+'_lift'] = round(after-before, 4) if before is not None and after is not None else None
            result['variants'].append(group)
        start, end = result['observation']
        all_gmv = sum(r['amount'] for source in ('online_mall', 'offline_store') for r in self.marketing.data.sources.get(source, []) if r.get('is_return') is False and start <= r['order_time'][:10] <= end)
        attributed = sum(e['amount'] for e in events if e['type'] in {'paid', 'repurchased'} and start <= e['timestamp'][:10] <= end)
        result['gmv_contribution'] = round(attributed/all_gmv, 4) if all_gmv and events and attributed <= all_gmv else None
        result['gmv_note'] = '同后测窗口内活动支付及复购收入 ÷ 全量有效订单GMV。分母缺失或活动收入超过全量GMV时不计算，请先同步订单以统一数据范围。'
        return result

    def evaluate(self, cid, mode='real'):
        c = self.marketing.campaign(cid)
        events = [e for e in self.store.read(f'state/events_{cid}.json', []) if e['simulated'] == (mode == 'simulated')]
        variants = []
        timeline = defaultdict(lambda: {'reached': 0, 'clicked': 0, 'paid': 0, 'revenue': 0})
        for e in events:
            point = timeline[e['timestamp'][:10]]
            if e['type'] in {'reached', 'clicked', 'paid'}:
                point[e['type']] += 1
            if e['type'] in {'paid', 'repurchased'}:
                point['revenue'] += e['amount']
        for variant in ('A', 'B'):
            subset = [e for e in events if e['variant'] == variant]
            counts = {kind: len({e['one_id'] for e in subset if e['type'] == kind}) for kind in ('reached', 'clicked', 'ordered', 'paid', 'repurchased')}
            target = c['group_counts'][variant]
            revenue = sum(e['amount'] for e in subset if e['type'] in {'paid', 'repurchased'})
            first_revenue = sum(e['amount'] for e in subset if e['type'] == 'paid')
            cost = sum(e['cost'] for e in subset)
            surveys = [e['score'] for e in subset if e['type'] == 'survey' and e.get('score') is not None]
            nps = 100 * (sum(s >= 9 for s in surveys) - sum(s <= 6 for s in surveys)) / len(surveys) if surveys else None
            rate = lambda a, b: round(a/b, 4) if b else None
            variants.append({'variant': variant, 'target': target, **counts, 'conversion_rate': rate(counts['paid'], target) if events else None,
                             'click_rate': rate(counts['clicked'], counts['reached']), 'order_rate': rate(counts['ordered'], counts['clicked']),
                             'payment_rate': rate(counts['paid'], counts['ordered']), 'repeat_rate': rate(counts['repurchased'], counts['paid']),
                             'revenue': round(revenue, 2), 'cost': round(cost, 2), 'roi': round((revenue-cost)/cost, 4) if cost else None,
                             'avg_order_amount': round(first_revenue/counts['paid'], 2) if counts['paid'] else None,
                             'nps': round(nps, 2) if nps is not None else None, 'survey_count': len(surveys),
                             'conversion_ci95': wilson(counts['paid'], target) if subset else None})
        a, b = variants
        pooled = (a['paid'] + b['paid']) / (a['target'] + b['target'])
        se = math.sqrt(pooled*(1-pooled)*(1/a['target'] + 1/b['target'])) if 0 < pooled < 1 else 0
        delta = b['paid']/b['target'] - a['paid']/a['target']
        z = delta / se if se else None
        p_value = math.erfc(abs(z)/math.sqrt(2)) if z is not None else None
        sufficient = all(v['paid'] >= 5 and v['target'] - v['paid'] >= 5 for v in variants)
        measured = bool(events)
        result = {'campaign_id': cid, 'mode': mode, 'data_available': measured, 'event_count': len(events), 'variants': variants,
                  'ab': {'absolute_uplift': round(delta, 4) if measured else None,
                         'relative_uplift': round(delta/(a['paid']/a['target']), 4) if a['paid'] and measured else None,
                         'p_value': round(p_value, 6) if sufficient and measured and p_value is not None else None,
                         'significant': p_value < .05 if sufficient and measured and p_value is not None else None,
                         'method': '随机等/不等比例固定分组，目标用户 ITT 转化率，两比例双侧 z 检验；每组成功和失败均≥5才报告显著性',
                         'sample_sufficient': sufficient},
                  'timeline': [{'date': k, **v, 'revenue': round(v['revenue'], 2)} for k, v in sorted(timeline.items())],
                  'unavailable_metrics': ['留存率提升需固定随访窗口与到期用户', '活跃率提升需活动前后同窗口活跃记录', 'NPS提升需前测评分；客服满意度不能替代NPS'],
                  'recommendations': ['尚无实测事件，请导入触达、点击与支付事件后评估。'] if not measured else
                     ['当前为模拟数据，仅用于演示流程。' if mode == 'simulated' else '按固定分组继续采集实测事件。',
                      '样本不足，暂不作显著性结论。' if not sufficient else '同时关注转化差异、置信区间和投放成本，避免反复查看结果后提前停止。']}
        result['pre_post'] = self.pre_post(cid, mode, events)
        if result['pre_post']:
            result['unavailable_metrics'] = []
        return result
