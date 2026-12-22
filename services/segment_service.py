from collections import Counter
from uuid import uuid4

from engines.cluster_engine import ClusterEngine
from engines.tag_engine import TAG_DEFINITIONS
from services.storage import now

RULE_FIELDS = {x[1] for x in TAG_DEFINITIONS} | {'category_count', 'category_group', 'engagement', 'rfm_score', 'service_count'}


def select_profiles(profiles, conditions, logic='and'):
    for rule in conditions:
        if rule['field'] not in RULE_FIELDS:
            raise ValueError(f'不支持的标签：{rule["field"]}')
        if rule['op'] not in {'eq', 'ne', 'gt', 'gte', 'lt', 'lte', 'in', 'contains'}:
            raise ValueError('不支持的条件运算符')
        if rule['op'] in {'gt', 'gte', 'lt', 'lte'} and (not isinstance(rule['value'], (int, float)) or isinstance(rule['value'], bool)):
            raise ValueError('数值比较条件必须提供数值')
        if rule['op'] == 'in' and not isinstance(rule['value'], list):
            raise ValueError('in 条件必须提供数组')
    def matches(p, rule):
        current, wanted, op = p.get(rule['field']), rule['value'], rule['op']
        if current is None:
            return op == 'eq' and wanted is None
        if op in {'gt', 'gte', 'lt', 'lte'} and not isinstance(current, (int, float)):
            return False
        if op == 'eq': return current == wanted
        if op == 'ne': return current != wanted
        if op == 'gt': return current > wanted
        if op == 'gte': return current >= wanted
        if op == 'lt': return current < wanted
        if op == 'lte': return current <= wanted
        if op == 'in': return current in wanted
        return str(wanted) in str(current)
    return [p for p in profiles if not conditions or (all if logic == 'and' else any)(matches(p, r) for r in conditions)]


class SegmentService:
    def __init__(self, data, store):
        self.data, self.store = data, store
        self.cluster = ClusterEngine()

    def summarize(self, users):
        count = len(users)
        return {'count': count, 'avg_monetary': round(sum(p['monetary'] for p in users) / max(count, 1), 2),
                'avg_frequency': round(sum(p['frequency'] for p in users) / max(count, 1), 2),
                'total_monetary': round(sum(p['monetary'] for p in users), 2),
                'lifecycle': dict(Counter(p['lifecycle'] for p in users)),
                'top_categories': dict(Counter(p['category_preference'] for p in users).most_common(5))}

    def list(self):
        return [{k: v for k, v in s.items() if k not in {'user_ids', 'model'}} | {'stale': s['snapshot_id'] != self.data.snapshot['id']} for s in self.store.read('segments/groups.json', [])]

    def get(self, sid):
        segment = next((s for s in self.store.read('segments/groups.json', []) if s['id'] == sid), None)
        if not segment:
            raise KeyError('分群不存在')
        return {**segment, 'stale': segment['snapshot_id'] != self.data.snapshot['id']}

    def save(self, segment):
        with self.store.lock:
            rows = self.store.read('segments/groups.json', [])
            rows.append(segment)
            self.store.write('segments/groups.json', rows)
            self.store.log('segment', f'创建分群 {segment["name"]}，{len(segment["user_ids"])} 个用户')
        return segment

    def rule(self, name, conditions, logic='and', persist=True):
        users = select_profiles(self.data.profiles, conditions, logic)
        segment = {'id': uuid4().hex[:12], 'name': name, 'type': 'rule', 'conditions': conditions, 'logic': logic,
                   'created_at': now(), 'snapshot_id': self.data.snapshot['id'], 'user_ids': [p['one_id'] for p in users], 'summary': self.summarize(users)}
        return self.save(segment) if persist else segment

    def algorithm(self, name, algorithm, n_clusters, eps, min_samples):
        result = self.cluster.run(self.data.profiles, algorithm, n_clusters, eps, min_samples)
        run_id = uuid4().hex[:12]
        self.store.write(f'segments/run_{run_id}.json', result)
        groups = []
        for cluster in result['clusters']:
            selected = set(cluster['user_ids'])
            groups.append(self.save({'id': uuid4().hex[:12], 'name': f'{name} · {cluster["name"]} {cluster["label"]}',
                'type': algorithm, 'run_id': run_id, 'created_at': now(), 'snapshot_id': self.data.snapshot['id'],
                'user_ids': cluster['user_ids'], 'summary': self.summarize([p for p in self.data.profiles if p['one_id'] in selected]),
                'metrics': result['metrics'], 'model': {k: v for k, v in result.items() if k not in {'assignments', 'clusters'}}}))
        return {'run_id': run_id, 'metrics': result['metrics'], 'groups': groups, 'features': result['features'], 'preprocessing': result['preprocessing']}

    def refresh(self, sid):
        with self.store.lock:
            s = self.get(sid)
            if s['type'] != 'rule':
                raise ValueError('算法分群请重新运行模型；不会覆盖历史分群快照')
            users = select_profiles(self.data.profiles, s['conditions'], s['logic'])
            s.update(user_ids=[p['one_id'] for p in users], summary=self.summarize(users), snapshot_id=self.data.snapshot['id'], refreshed_at=now())
            s.pop('stale', None)
            groups = self.store.read('segments/groups.json', [])
            self.store.write('segments/groups.json', [s if item['id'] == sid else item for item in groups])
            return s

