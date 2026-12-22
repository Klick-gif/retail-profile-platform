from collections import Counter, defaultdict
from datetime import datetime

import numpy as np

TAG_DEFINITIONS = [
    ('基础属性', 'age', '年龄', '有效年龄 0–120，异常值留空，不猜测年龄', 'number'),
    ('基础属性', 'gender', '性别', '统一为男 女 未知', 'category'),
    ('基础属性', 'city', '城市', '会员系统优先，缺失时回填其他渠道', 'category'),
    ('基础属性', 'occupation', '职业', '会员系统优先，缺失标记未知', 'category'),
    ('基础属性', 'income_level', '收入水平', '保留来源中明确提供的收入等级', 'category'),
    ('消费行为', 'frequency', '消费频次', '观察期内未退货且退货状态已知的有效订单数', 'number'),
    ('消费行为', 'avg_order_amount', '客单价', '净消费额 ÷ 有效消费频次', 'number'),
    ('消费行为', 'category_preference', '品类偏好', '有效订单数量最多的品类', 'category'),
    ('消费行为', 'purchase_period', '购买时段', '有效订单最多的小时段；来源缺失具体时间时排除', 'category'),
    ('消费行为', 'payment_preference', '支付偏好', '有效订单中出现最多的支付方式', 'category'),
    ('交易特征', 'first_order', '首单时间', '最早有效消费订单时间', 'date'),
    ('交易特征', 'monetary', '累计净消费', '未退货且退货状态已知订单的金额合计', 'number'),
    ('交易特征', 'return_rate', '退货率', '已知退货标记中的退货订单数 ÷ 标记已知订单数', 'number'),
    ('交易特征', 'coupon_rate', '优惠券使用率', '有效消费订单中已知用券状态的用券比例', 'number'),
    ('交易特征', 'recency', '距最近消费天数', '观察日减最近有效消费日期，未购为空', 'number'),
    ('互动行为', 'browse_count', '浏览次数', '社交渠道最新账户快照合计', 'number'),
    ('互动行为', 'collect_count', '收藏次数', '社交渠道最新账户快照合计', 'number'),
    ('互动行为', 'share_count', '分享次数', '社交渠道最新账户快照合计', 'number'),
    ('互动行为', 'comment_count', '评价次数', '社交渠道最新账户快照合计', 'number'),
    ('心理偏好', 'price_sensitivity', '价格敏感度', '优惠券比例代理：≥0.6 高 ≥0.3 中，未知状态不计算', 'category'),
    ('心理偏好', 'promotion_sensitivity', '促销敏感度', '用券比例代理，不能推断因果促销效果', 'category'),
    ('心理偏好', 'brand_loyalty', '品牌忠诚度', '数据无品牌字段，明确标记无法计算', 'category'),
    ('心理偏好', 'new_product_trial', '新品尝试度', '数据无商品上新日期，明确标记无法计算', 'category'),
    ('生命周期', 'lifecycle', '生命周期', '首单或注册≤30天新客；最近消费≤30天活跃；≤90天沉睡；>90天流失；无消费未购客', 'category'),
    ('生命周期', 'stage', '成长阶段', '新客 成长期 成熟期 衰退期 流失期 待转化', 'category'),
    ('分群标签', 'value_group', '价值分层', '有效消费者 RFM 百分位均值；≥0.67 高 ≥0.34 中，其余低', 'category'),
    ('分群标签', 'behavior_group', '行为分层', '频次和客单价中位数划分；另保留品类覆盖数', 'category'),
    ('分群标签', 'preference_group', '偏好分层', '用券比例高为促销驱动；客单价高为高客单偏好；其余常规消费', 'category'),
]


class TagEngine:
    def build(self, sources, reference_date=''):
        users = defaultdict(dict)
        orders, social, service = defaultdict(list), defaultdict(list), defaultdict(list)
        timestamps = []
        priority = ['member_system', 'online_mall', 'offline_store', 'profile_upload', 'social_media', 'service_records']
        for source in priority:
            for row in sources.get(source, []):
                uid = row['one_id']
                user = users[uid]
                user.setdefault('source_ids', {})
                user.setdefault('channels', set()).add(source)
                user['source_ids'].setdefault(source, set()).add(row.get('user_id', ''))
                for key in ('gender', 'age', 'city', 'occupation', 'income_level', 'register_time', 'member_level', 'points'):
                    value = row.get(key)
                    if value is not None and value != '' and value != '未知' and user.get(key) in (None, '', '未知'):
                        user[key] = value
                for key in ('order_time', 'last_active_time', 'service_time', 'data_update_time'):
                    if row.get(key):
                        timestamps.append(row[key])
                if source in ('online_mall', 'offline_store'):
                    orders[uid].append(row)
                elif source == 'social_media':
                    social[uid].append(row)
                elif source == 'service_records':
                    service[uid].append(row)
                elif source == 'profile_upload':
                    user['imported_features'] = {k: row.get(k) for k in ('frequency', 'monetary', 'avg_order_amount')}
        as_of = datetime.fromisoformat(reference_date or max(timestamps, default=datetime.now().isoformat())).replace(hour=23, minute=59, second=59)
        profiles = []
        for uid, base in users.items():
            all_orders = [r for r in orders[uid] if datetime.fromisoformat(r['order_time']) <= as_of]
            valid = [r for r in all_orders if r.get('is_return') is False]
            known_returns = [r for r in all_orders if r.get('is_return') is not None]
            known_coupons = [r for r in valid if r.get('coupon_used') is not None]
            imported = base.get('imported_features', {}) if not all_orders else {}
            frequency = len(valid) if not imported else int(imported.get('frequency') or 0)
            monetary = sum(r['amount'] for r in valid) if not imported else float(imported.get('monetary') or 0)
            dates = sorted(r['order_time'] for r in valid)
            recency = max(0, (as_of.date() - datetime.fromisoformat(dates[-1]).date()).days) if dates else None
            first_days = (as_of.date() - datetime.fromisoformat(dates[0]).date()).days if dates else None
            registered = base.get('register_time')
            registered_days = (as_of.date() - datetime.fromisoformat(registered).date()).days if registered else None
            new = (first_days is not None and 0 <= first_days <= 30) or (not dates and registered_days is not None and 0 <= registered_days <= 30)
            lifecycle = '新客' if new else '未购客' if recency is None else '活跃客' if recency <= 30 else '沉睡客' if recency <= 90 else '流失客'
            stage = '新客' if new else '待转化' if recency is None else ('成熟期' if frequency >= 5 else '成长期') if recency <= 30 else '衰退期' if recency <= 90 else '流失期'
            coupon_rate = sum(r['coupon_used'] for r in known_coupons) / len(known_coupons) if known_coupons else None
            categories = Counter(r.get('category') or '未知' for r in valid)
            periods = Counter(('凌晨' if int(r['order_time'][11:13]) < 6 else '上午' if int(r['order_time'][11:13]) < 12 else '下午' if int(r['order_time'][11:13]) < 18 else '晚间') for r in valid if r['order_time'][11:19] != '00:00:00')
            # Snapshots after an explicit observation cutoff must not leak into profiles.
            socials = [r for r in social[uid] if not r.get('last_active_time') or datetime.fromisoformat(r['last_active_time']) <= as_of]
            services = [r for r in service[uid] if datetime.fromisoformat(r['service_time']) <= as_of]
            satisfaction = [r['satisfaction'] for r in services if r.get('satisfaction') is not None]
            p = {k: base.get(k, '未知') for k in ('gender', 'city', 'occupation', 'income_level', 'member_level')}
            p.update({'one_id': uid, 'age': base.get('age'), 'points': base.get('points', 0), 'register_time': registered,
                      'channels': sorted(base['channels']), 'source_ids': {k: sorted(v) for k, v in base['source_ids'].items()},
                      'frequency': frequency, 'monetary': round(monetary, 2), 'order_count': len(all_orders),
                      'avg_order_amount': round(monetary / frequency, 2) if frequency else 0,
                      'first_order': dates[0] if dates else None, 'last_order': dates[-1] if dates else None,
                      'recency': recency, 'return_rate': round(sum(r['is_return'] for r in known_returns) / len(known_returns), 4) if known_returns else None,
                      'coupon_rate': round(coupon_rate, 4) if coupon_rate is not None else None,
                      'category_preference': categories.most_common(1)[0][0] if categories else '未知',
                      'category_count': len(categories), 'category_distribution': dict(categories),
                      'purchase_period': periods.most_common(1)[0][0] if periods else '未知',
                      'payment_preference': Counter(r.get('payment_method') or '未知' for r in valid).most_common(1)[0][0] if valid else '未知',
                      'price_sensitivity': '未知' if coupon_rate is None else '高' if coupon_rate >= .6 else '中' if coupon_rate >= .3 else '低',
                      'promotion_sensitivity': '未知' if coupon_rate is None else '高' if coupon_rate >= .6 else '中' if coupon_rate >= .3 else '低',
                      'brand_loyalty': '无法计算', 'new_product_trial': '无法计算',
                      'lifecycle': lifecycle, 'stage': stage, 'service_count': len(services),
                      'satisfaction': round(float(np.mean(satisfaction)), 2) if satisfaction else None,
                      'feature_source': '导入汇总' if imported else '订单计算'})
            for key in ('browse_count', 'collect_count', 'share_count', 'comment_count'):
                p[key] = int(sum(r.get(key) or 0 for r in socials))
            p['engagement'] = p['browse_count'] + 3 * p['collect_count'] + 5 * p['share_count'] + 2 * p['comment_count']
            profiles.append(p)
        active = [p for p in profiles if p['frequency'] > 0]
        for key in ('frequency', 'monetary', 'recency'):
            values = np.array([p[key] if p[key] is not None else 10**9 for p in active])
            if len(values):
                import pandas as pd
                ranks = pd.Series(values).rank(method='average', pct=True, ascending=(key != 'recency')).tolist()
                for p, rank in zip(active, ranks):
                    p[key + '_score'] = round(rank, 4)
        frequency_mid = float(np.median([p['frequency'] for p in active])) if active else 0
        amount_mid = float(np.median([p['avg_order_amount'] for p in active])) if active else 0
        for p in profiles:
            p['rfm_score'] = round(sum(p.get(k + '_score', 0) for k in ('frequency', 'monetary', 'recency')) / 3, 4)
            p['value_group'] = '高价值用户' if p['rfm_score'] >= .67 else '中价值用户' if p['rfm_score'] >= .34 else '低价值用户'
            p['behavior_group'] = ('高频' if p['frequency'] >= frequency_mid else '低频') + ('高客单' if p['avg_order_amount'] >= amount_mid else '低客单') if p['frequency'] else '未消费'
            p['category_group'] = '多品类用户' if p['category_count'] >= 3 else '单品类用户' if p['category_count'] == 1 else '双品类用户' if p['category_count'] == 2 else '未消费'
            p['preference_group'] = '促销驱动型' if (p['coupon_rate'] or 0) >= .6 else '高客单偏好型' if p['avg_order_amount'] >= amount_mid and p['frequency'] else '常规消费型'
        return sorted(profiles, key=lambda p: p['one_id']), as_of.date().isoformat(), {'frequency_median': frequency_mid, 'amount_median': amount_mid}

    def definitions(self, profiles):
        result = []
        for group, key, label, formula, kind in TAG_DEFINITIONS:
            values = [p.get(key) for p in profiles if p.get(key) is not None and p.get(key) not in ('未知', '无法计算')]
            numeric = [v for v in values if isinstance(v, (int, float))]
            variance = float(np.var(numeric)) if numeric else None
            coverage = len(values) / max(len(profiles), 1)
            result.append({'group': group, 'key': key, 'label': label, 'formula': formula, 'type': kind,
                           'coverage': round(coverage, 4), 'distinct': len(set(values)), 'variance': variance,
                           'selected_for_clustering': key in {'frequency', 'monetary', 'recency', 'avg_order_amount', 'coupon_rate', 'return_rate', 'browse_count'}})
        return result

