from collections import Counter, defaultdict

from engines.tag_engine import TAG_DEFINITIONS


class ProfileService:
    def __init__(self, data):
        self.data = data

    def query(self, search='', lifecycle='', value_group='', city='', page=1, page_size=20, sort='monetary', descending=True):
        rows = self.data.profiles
        if search:
            key = search.casefold()
            rows = [p for p in rows if key in str(p['one_id']).casefold() or any(key in str(ids).casefold() for ids in p['source_ids'].values())]
        for field, value in (('lifecycle', lifecycle), ('value_group', value_group), ('city', city)):
            if value:
                rows = [p for p in rows if p.get(field) == value]
        allowed = {'monetary', 'frequency', 'recency', 'age', 'rfm_score', 'one_id'}
        if sort not in allowed:
            raise ValueError('不支持的排序字段')
        rows = sorted(rows, key=lambda p: (p.get(sort) is not None, p.get(sort) or 0), reverse=descending)
        start = (page - 1) * page_size
        return {'total': len(rows), 'items': rows[start:start + page_size], 'page': page, 'page_size': page_size}

    def detail(self, uid):
        p = next((p for p in self.data.profiles if p['one_id'] == uid), None)
        if p is None:
            raise KeyError('用户不存在')
        orders = [r for source in ('online_mall', 'offline_store') for r in self.data.sources.get(source, []) if r['one_id'] == uid and r['order_time'][:10] <= self.data.snapshot['reference_date']]
        return {**p, 'recent_orders': sorted(orders, key=lambda r: r['order_time'], reverse=True)[:20]}

    def distributions(self, field):
        allowed = {x[1] for x in TAG_DEFINITIONS} | {'category_group', 'preference_group'}
        if field not in allowed:
            raise ValueError('未知标签字段')
        values = [p.get(field) for p in self.data.profiles]
        if any(isinstance(v, (int, float)) for v in values if v is not None):
            import numpy as np
            numbers = [v for v in values if isinstance(v, (int, float))]
            bin_count = min(8, len(set(numbers)))
            is_rate = field in {'coupon_rate', 'return_rate'}
            if is_rate and bin_count == 1:
                items = [{'name': f'{numbers[0]:.2%}', 'value': len(numbers)}]
            else:
                counts, edges = np.histogram(numbers, bins=bin_count)
                if is_rate:
                    # Bin edges can fall between the four-decimal profile rates.
                    boundaries = [f'{edge * 100:.3f}'.rstrip('0').rstrip('.') + '%' for edge in edges]
                else:
                    boundaries = [f'{edge:.0f}' for edge in edges]
                items = [{'name': f'{left}–{right}', 'value': int(count)}
                         for left, right, count in zip(boundaries, boundaries[1:], counts)]
            missing = sum(v is None for v in values)
            if missing:
                items.append({'name': '缺失', 'value': missing})
        else:
            items = [{'name': str(k) if k is not None else '缺失', 'value': v} for k, v in Counter(values).most_common(30)]
        return {'field': field, 'items': items}

    def dashboard(self):
        rows = self.data.profiles
        total = sum(p['monetary'] for p in rows)
        frequency = sum(p['frequency'] for p in rows)
        months = defaultdict(lambda: {'gmv': 0, 'orders': 0, 'users': set()})
        for source in ('online_mall', 'offline_store'):
            for order in self.data.sources.get(source, []):
                if order.get('is_return') is False and order['order_time'][:10] <= self.data.snapshot['reference_date']:
                    m = months[order['order_time'][:7]]
                    m['gmv'] += order['amount']
                    m['orders'] += 1
                    m['users'].add(order['one_id'])
        trends = [{'month': k, 'gmv': round(v['gmv'], 2), 'orders': v['orders'], 'users': len(v['users'])} for k, v in sorted(months.items())]
        return {'snapshot': self.data.snapshot, 'metrics': {'users': len(rows), 'net_gmv': round(total, 2), 'orders': frequency,
                'avg_order_amount': round(total / frequency, 2) if frequency else 0,
                'repeat_purchase_rate': round(sum(p['frequency'] >= 2 for p in rows) / max(sum(p['frequency'] > 0 for p in rows), 1), 4),
                'active_rate': round(sum(p['lifecycle'] in ('活跃客', '新客') for p in rows) / max(len(rows), 1), 4)},
                'trends': trends, 'lifecycle': self.distributions('lifecycle')['items'], 'value_groups': self.distributions('value_group')['items'],
                'categories': self.distributions('category_preference')['items'], 'cities': self.distributions('city')['items'][:10]}

