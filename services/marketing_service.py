import hashlib
import random
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from uuid import uuid4

from services.segment_service import select_profiles
from services.storage import now

TEMPLATES = [
    {'id': 'welcome', 'name': '新客首单激活', 'objective': '引导首次消费', 'conditions': [{'field': 'lifecycle', 'op': 'in', 'value': ['新客', '未购客']}], 'channel': 'APP推送', 'content': '欢迎加入！为你准备了首单专属礼遇，去看看你感兴趣的{category}。', 'offer': '首单满100减15'},
    {'id': 'vip', 'name': '高价值会员维护', 'objective': '维护长期复购', 'conditions': [{'field': 'value_group', 'op': 'eq', 'value': '高价值用户'}], 'channel': 'APP推送', 'content': '感谢一路相伴！你的会员专属权益已更新，精选{category}为你优先呈现。', 'offer': 'VIP积分双倍'},
    {'id': 'wake', 'name': '沉睡用户唤醒', 'objective': '恢复购买活跃', 'conditions': [{'field': 'lifecycle', 'op': 'eq', 'value': '沉睡客'}], 'channel': '短信', 'content': '好久不见！你喜爱的{category}有了新选择，专属回归礼已为你备好。', 'offer': '满150减30'},
    {'id': 'winback', 'name': '流失用户挽回', 'objective': '召回并收集反馈', 'conditions': [{'field': 'lifecycle', 'op': 'eq', 'value': '流失客'}], 'channel': '短信', 'content': '期待再次相遇！回归权益已到账，欢迎体验{category}，也期待听到你的建议。', 'offer': '满200减50并邀请调研'},
    {'id': 'cross', 'name': '关联品类交叉销售', 'objective': '扩展消费品类', 'conditions': [{'field': 'category_count', 'op': 'lte', 'value': 2}, {'field': 'frequency', 'op': 'gte', 'value': 2}], 'channel': '社交媒体', 'content': '从你喜欢的{category}出发，发现更多生活好物。组合选购享专属礼遇。', 'offer': '组合购满2件95折'},
]
EVENT_ORDER = ['reached', 'clicked', 'ordered', 'paid', 'repurchased']


class MarketingService:
    def __init__(self, data, segments, store):
        self.data, self.segments, self.store = data, segments, store
        if self.store.read('state/templates.json') is None:
            self.store.write('state/templates.json', [{**t, 'version': 1, 'updated_at': now(), 'history': []} for t in TEMPLATES])

    def templates(self):
        return self.store.read('state/templates.json', [])

    def save_template(self, values, tid=None):
        select_profiles([], values['conditions'])
        with self.store.lock:
            templates = self.templates()
            existing = next((t for t in templates if t['id'] == tid), None)
            if tid and not existing:
                raise KeyError('策略模板不存在')
            item = {**values, 'id': tid or uuid4().hex[:12], 'version': existing['version'] + 1 if existing else 1, 'updated_at': now(),
                    'history': existing['history'] + [{k: v for k, v in existing.items() if k != 'history'}] if existing else []}
            self.store.write('state/templates.json', [item if t['id'] == tid else t for t in templates] if existing else templates + [item])
            self.store.log('template', f'保存策略 {item["name"]} v{item["version"]}')
            return item

    def matches(self, segment_id=None):
        users = self.data.profiles
        if segment_id:
            ids = set(self.segments.get(segment_id)['user_ids'])
            users = [p for p in users if p['one_id'] in ids]
        return [{**t, 'matched_users': len(select_profiles(users, t['conditions']))} for t in self.templates()]

    def campaigns(self):
        return [{k: v for k, v in c.items() if k != 'assignments'} for c in self.store.read('state/campaigns.json', [])]

    def campaign(self, cid):
        c = next((c for c in self.store.read('state/campaigns.json', []) if c['id'] == cid), None)
        if not c:
            raise KeyError('活动不存在')
        return c

    def create_campaign(self, values):
        template = next((t for t in self.templates() if t['id'] == values['template_id']), None)
        if not template:
            raise KeyError('策略模板不存在')
        users = self.data.profiles
        if values.get('segment_id'):
            segment = self.segments.get(values['segment_id'])
            if segment['stale']:
                raise ValueError('分群快照已过期，请先刷新规则分群或重新运行算法')
            ids = set(segment['user_ids'])
            users = [p for p in users if p['one_id'] in ids]
        users = select_profiles(users, template['conditions'])
        seed = values.get('seed', 42)
        users = sorted(users, key=lambda p: hashlib.sha256(f'{seed}:{p["one_id"]}'.encode()).hexdigest())
        affordable = int(Decimal(str(values['budget'])) / Decimal(str(values['cost_per_contact']))) if values['cost_per_contact'] else len(users)
        limit = min(values.get('max_users', 1000), affordable)
        users = users[:limit]
        if len(users) < 2:
            raise ValueError('匹配人群与预算至少需要覆盖 2 个用户，才能建立 A/B 分组')
        split = max(1, min(len(users) - 1, round(len(users) * values.get('treatment_ratio', .5))))
        assignments = {p['one_id']: 'B' if i < split else 'A' for i, p in enumerate(users)}
        c = {**values, 'id': uuid4().hex[:12], 'created_at': now(), 'status': 'queued', 'snapshot_id': self.data.snapshot['id'],
             'reference_date': self.data.snapshot['reference_date'], 'target_count': len(users), 'assignments': assignments,
             'template_snapshot': template, 'delivery_mode': 'local_outbox', 'group_counts': {'A': len(users) - split, 'B': split},
             'note': '本地投放任务与出站队列；尚未连接短信或推送供应商，不会向真实用户发送消息。'}
        with self.store.lock:
            self.store.write('state/campaigns.json', self.store.read('state/campaigns.json', []) + [c])
            outbox = [{'campaign_id': c['id'], 'one_id': p['one_id'], 'variant': assignments[p['one_id']], 'channel': values['channel'],
                       'content': (template['content'].replace('{category}', p['category_preference']) if assignments[p['one_id']] == 'B' else values.get('control_content', '精选好物，欢迎到店选购。')),
                       'status': 'queued', 'cost_per_contact': values['cost_per_contact']} for p in users]
            self.store.write(f'reports/outbox_{c["id"]}.json', outbox)
            self.store.log('campaign', f'创建本地投放任务 {c["name"]}，{len(users)} 个用户')
        return {k: v for k, v in c.items() if k != 'assignments'}

    def add_events(self, cid, events, simulated=False):
        campaign = self.campaign(cid)
        with self.store.lock:
            existing = self.store.read(f'state/events_{cid}.json', [])
            accepted = list(existing)
            identifiers = {e['event_id'] for e in existing}
            stages = {}
            # Real and simulated funnels must each satisfy prerequisites independently.
            for event in existing:
                stages.setdefault((event['one_id'], event['simulated']), set()).add(event['type'])
            new_count = 0
            for event in events:
                if event['event_id'] in identifiers:
                    prior = next(e for e in accepted if e['event_id'] == event['event_id'])
                    if any(prior.get(k) != event.get(k) for k in ('one_id', 'type', 'amount', 'cost', 'score')) or prior['simulated'] != simulated:
                        raise ValueError('相同 event_id 的事件内容冲突')
                    continue
                if event['one_id'] not in campaign['assignments']:
                    raise ValueError('事件用户不属于活动分组')
                types = stages.setdefault((event['one_id'], simulated), set())
                kind = event['type']
                if kind in EVENT_ORDER and EVENT_ORDER.index(kind) > 0 and EVENT_ORDER[EVENT_ORDER.index(kind) - 1] not in types:
                    raise ValueError(f'{kind} 缺少前置事件 {EVENT_ORDER[EVENT_ORDER.index(kind) - 1]}')
                if kind in {'paid', 'repurchased'} and event.get('amount', 0) <= 0:
                    raise ValueError('支付和复购事件必须提供正金额')
                if kind == 'survey' and event.get('score') is None:
                    raise ValueError('NPS 调研必须提供 0–10 分评分')
                if kind in types:
                    raise ValueError('同一用户同类漏斗事件仅接收一次，请复用原 event_id 重试')
                enriched = {**event, 'simulated': simulated, 'variant': campaign['assignments'][event['one_id']], 'received_at': now()}
                accepted.append(enriched)
                types.add(kind)
                identifiers.add(event['event_id'])
                new_count += 1
            self.store.write(f'state/events_{cid}.json', accepted)
            self.store.log('events', f'活动 {cid} 新增 {new_count} 条{"模拟" if simulated else "实测"}事件')
            return {'accepted': new_count, 'duplicates': len(events) - new_count, 'total': len(accepted)}

    def simulate(self, cid, seed=42):
        campaign = self.campaign(cid)
        if any(e['simulated'] for e in self.store.read(f'state/events_{cid}.json', [])):
            raise ValueError('该活动已有模拟记录，避免重复模拟，请新建活动')
        rng, events = random.Random(seed), []
        base_time = datetime.now(timezone.utc)
        for uid, variant in campaign['assignments'].items():
            reached = rng.random() < .92
            clicked = reached and rng.random() < (.34 if variant == 'B' else .24)
            ordered = clicked and rng.random() < .6
            paid = ordered and rng.random() < .85
            repurchased = paid and rng.random() < .18
            for index, (kind, present) in enumerate(zip(EVENT_ORDER, [reached, clicked, ordered, paid, repurchased])):
                if present:
                    events.append({'event_id': f'sim-{uid}-{kind}', 'one_id': uid, 'type': kind,
                                   'amount': round(rng.uniform(60, 380), 2) if kind in {'paid', 'repurchased'} else 0,
                                   'cost': campaign['cost_per_contact'] if kind == 'reached' else 0, 'score': None,
                                   'timestamp': (base_time + timedelta(minutes=index)).isoformat()})
        return self.add_events(cid, events, simulated=True)
