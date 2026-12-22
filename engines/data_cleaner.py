"""Schema normalization, auditable cleaning, and explicit-key identity resolution."""
import hashlib
import math
import re
from collections import Counter
from datetime import datetime

import numpy as np
import pandas as pd

SOURCE_NAMES = {'online_mall': '线上商城', 'offline_store': '线下门店', 'member_system': '会员系统',
                'social_media': '社交媒体', 'service_records': '客服记录', 'profile_upload': '画像导入'}
REQUIRED = {'online_mall': {'order_id', 'order_time', 'amount'}, 'offline_store': {'order_id', 'order_time', 'amount'},
            'member_system': {'user_id'}, 'social_media': {'user_id'}, 'service_records': {'record_id', 'service_time'},
            'profile_upload': {'user_id', 'frequency', 'monetary'}}
DATE_FIELDS = {'order_time', 'register_time', 'data_update_time', 'last_active_time', 'service_time'}
MISSING = {'', 'nan', 'none', 'null', 'nat', 'n/a', '--'}


def text(value):
    return '' if str(value).strip().lower() in MISSING else str(value).strip()


def number(value):
    try:
        if isinstance(value, str):
            value = value.strip().removeprefix('¥').removeprefix('￥').removesuffix('元').strip().replace(',', '')
        n = float(value)
        return n if math.isfinite(n) else None
    except (ValueError, TypeError):
        return None


def date_value(value):
    value = text(value)
    if not value:
        return None
    value = value.replace('年', '-').replace('月', '-').replace('日', '').replace('/', '-')
    try:
        parsed = datetime.fromisoformat(value.replace('Z', '+00:00'))
        return parsed.replace(tzinfo=None).isoformat(sep=' ', timespec='seconds')
    except ValueError:
        return None


def boolean(value):
    normalized = text(value).lower()
    if normalized in {'是', '1', '1.0', 'true', 'yes', 'y'}:
        return True
    if normalized in {'否', '0', '0.0', 'false', 'no', 'n'}:
        return False
    return None


def aliases(row, source):
    result = []
    for field, prefix in [('phone', 'phone'), ('member_no', 'member'), ('platform_account', 'account')]:
        value = text(row.get(field, ''))
        if field == 'phone':
            value = re.sub(r'[\s\-+]', '', value)
            if value.startswith('86') and len(value) == 13:
                value = value[2:]
            if not re.fullmatch(r'1\d{10}', value):
                continue
        if value:
            result.append(f'{prefix}:{value}')
    if text(row.get('user_id', '')):
        result.append(f'{source}:{row["user_id"]}')
    return result


class DataCleaner:
    def clean(self, frame: pd.DataFrame, source: str):
        missing = REQUIRED[source] - set(frame.columns)
        if missing:
            raise ValueError(f'缺少必要字段：{", ".join(sorted(missing))}')
        frame = frame.fillna('').astype(str)
        frame.columns = [c.strip().lstrip('\ufeff') for c in frame.columns]
        rows, rejected, issues = [], [], Counter()
        for line, raw in enumerate(frame.to_dict('records'), start=2):
            row = {k: text(v) for k, v in raw.items()}
            flags = []
            for key in DATE_FIELDS & row.keys():
                original = row[key]
                row[key] = date_value(original)
                if original and row[key] is None:
                    flags.append('invalid_date')
            if 'gender' in row:
                row['gender'] = {'m': '男', 'male': '男', '男': '男', '1': '男', 'f': '女', 'female': '女', '女': '女', '0': '女'}.get(row['gender'].lower(), '未知')
            if 'age' in row:
                age = number(row['age'])
                if age is None or not 0 <= age <= 120:
                    flags.append('invalid_or_missing_age')
                    row['age'] = None
                else:
                    row['age'] = int(age)
            for key in {'amount', 'quantity', 'points', 'satisfaction', 'browse_count', 'collect_count', 'share_count', 'comment_count', 'frequency', 'monetary', 'avg_order_amount'} & row.keys():
                value = number(row[key])
                if key == 'satisfaction':
                    if value is not None and not 1 <= value <= 5:
                        value = None
                        flags.append('invalid_satisfaction')
                elif value is None or value < 0:
                    flags.append(f'invalid_{key}')
                    value = None
                row[key] = value
            for key in {'coupon_used', 'is_return'} & row.keys():
                row[key] = boolean(row[key])
                if row[key] is None:
                    flags.append(f'unknown_{key}')
            reason = None
            if source in {'online_mall', 'offline_store'}:
                if not row.get('order_id') or not row.get('order_time') or row.get('amount') is None:
                    reason = 'invalid_order'
                if row.get('quantity') is None or row.get('quantity', 0) <= 0:
                    reason = 'invalid_quantity'
            if source == 'service_records' and (not row.get('record_id') or not row.get('service_time')):
                reason = 'invalid_service_record'
            if source == 'profile_upload' and (row.get('frequency') is None or row.get('monetary') is None):
                reason = 'invalid_profile'
            if not aliases(row, source):
                reason = 'missing_identity'
            issues.update(set(flags))
            if reason:
                issues[reason] += 1
                rejected.append({'line': line, 'reason': reason})
            else:
                row['_source'] = source
                rows.append(row)
        # Keep the most recently updated snapshot; business IDs are source-scoped.
        if source == 'member_system':
            rows.sort(key=lambda r: r.get('data_update_time') or '')
        elif source == 'social_media':
            rows.sort(key=lambda r: r.get('last_active_time') or '')
        key_field = 'order_id' if source in {'online_mall', 'offline_store'} else 'record_id' if source == 'service_records' else 'user_id'
        unique, duplicates, conflicts = {}, 0, 0
        for row in rows:
            key = row.get(key_field) or '|'.join(aliases(row, source))
            if key in unique:
                duplicates += 1
                if row != unique[key]:
                    conflicts += 1
            unique[key] = row
        rows = list(unique.values())
        amounts = [r['amount'] for r in rows if r.get('amount') is not None]
        if amounts:
            q1, q3 = np.quantile(amounts, [.25, .75])
            threshold = float(q3 + 3 * (q3 - q1))
            issues['high_amount_flagged_retained'] = sum(v > threshold for v in amounts)
        report = {'source': source, 'name': SOURCE_NAMES[source], 'input_rows': len(frame), 'clean_rows': len(rows),
                  'rejected_rows': len(rejected), 'duplicate_rows': duplicates, 'conflicting_duplicate_rows': conflicts,
                  'issues': dict(issues), 'rejected_sample': rejected[:30],
                  'quality_score': round(100 * len(rows) / max(len(frame), 1), 2)}
        return rows, report

    def resolve(self, sources, registry=None):
        parent = {}
        def find(x):
            parent.setdefault(x, x)
            while parent[x] != x:
                parent[x] = parent[parent[x]]
                x = parent[x]
            return x
        def union(a, b):
            a, b = find(a), find(b)
            if a != b:
                parent[max(a, b)] = min(a, b)
        for source, rows in sources.items():
            for row in rows:
                keys = aliases(row, source)
                for key in keys:
                    union(keys[0], key)
        groups = {}
        for key in list(parent):
            groups.setdefault(find(key), []).append(key)
        mapping, merged = {}, []
        old = registry or {}
        for group in groups.values():
            previous = sorted({old[key] for key in group if key in old})
            one_id = previous[0] if previous else 'U' + hashlib.sha256(min(group).encode()).hexdigest()[:12].upper()
            if len(previous) > 1:
                merged.append({'canonical': one_id, 'merged': previous[1:]})
            for key in group:
                mapping[key] = one_id
        for source, rows in sources.items():
            for row in rows:
                row['one_id'] = mapping[aliases(row, source)[0]]
        # Retain aliases from old snapshots to preserve IDs across future imports.
        return {**old, **mapping}, merged

