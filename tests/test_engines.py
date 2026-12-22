import math

import pandas as pd
import pytest

from engines.cluster_engine import ClusterEngine
from engines.data_cleaner import DataCleaner, date_value, number
from engines.tag_engine import TagEngine


def test_cleaning_currency_dates_and_quarantine():
    frame = pd.DataFrame([
        {'order_id': 'A', 'user_id': '1', 'order_time': '2026年09月01日', 'amount': '¥1,200.50', 'quantity': '2', 'age': '999', 'is_return': '否', 'coupon_used': 'unknown'},
        {'order_id': 'A', 'user_id': '1', 'order_time': '2026/09/01', 'amount': '1200.50元', 'quantity': '2', 'age': '999', 'is_return': 'false', 'coupon_used': ''},
        {'order_id': 'B', 'user_id': '2', 'order_time': 'wrong', 'amount': '-30', 'quantity': '1'},
    ])
    rows, report = DataCleaner().clean(frame, 'online_mall')
    assert len(rows) == 1
    assert rows[0]['amount'] == 1200.5 and rows[0]['age'] is None
    assert rows[0]['coupon_used'] is None and rows[0]['is_return'] is False
    assert report['input_rows'] == report['clean_rows'] + report['duplicate_rows'] + report['rejected_rows']
    assert report['duplicate_rows'] == 1 and report['rejected_rows'] == 1
    assert rows[0]['order_time'] == '2026-09-01 00:00:00'


@pytest.mark.parametrize('value', ['inf', 'NaN', '-inf', 'invalid'])
def test_nonfinite_numeric(value):
    assert number(value) is None


def test_identity_only_explicit_keys_and_persistence():
    sources = {'member_system': [{'user_id': 'MB001', 'phone': '13800000001', 'member_no': 'M1'}],
               'offline_store': [{'user_id': 'OS900', 'member_no': 'M1'}],
               'online_mall': [{'user_id': 'OM001', 'phone': '13800000001', 'platform_account': 'alice'}, {'user_id': 'OM002', 'phone': '13800000002'}],
               'social_media': [{'user_id': 'SM777', 'platform_account': 'alice'}, {'user_id': 'SM002'}]}
    cleaner = DataCleaner()
    mapping, merged = cleaner.resolve(sources)
    uid = sources['member_system'][0]['one_id']
    assert sources['offline_store'][0]['one_id'] == sources['online_mall'][0]['one_id'] == sources['social_media'][0]['one_id'] == uid
    assert sources['online_mall'][1]['one_id'] != sources['social_media'][1]['one_id']
    assert not merged
    sources['member_system'][0]['member_no'] = 'NEW_KEY_SORTS_BEFORE'
    newer, _ = cleaner.resolve(sources, mapping)
    assert newer['phone:13800000001'] == uid


def test_tag_return_and_unknown_status_do_not_inflate_revenue():
    orders = [{'one_id': 'U1', 'user_id': 'O1', 'order_time': '2026-09-01 12:00:00', 'amount': 100, 'is_return': False, 'coupon_used': True, 'category': 'A'},
              {'one_id': 'U1', 'user_id': 'O1', 'order_time': '2026-09-02 12:00:00', 'amount': 900, 'is_return': True, 'coupon_used': False},
              {'one_id': 'U1', 'user_id': 'O1', 'order_time': '2026-09-03 12:00:00', 'amount': 800, 'is_return': None, 'coupon_used': None},
              {'one_id': 'U1', 'user_id': 'O1', 'order_time': '2026-10-01 12:00:00', 'amount': 500, 'is_return': False, 'coupon_used': True}]
    profiles, reference, _ = TagEngine().build({'online_mall': orders}, '2026-09-15')
    user = profiles[0]
    assert user['monetary'] == 100 and user['frequency'] == 1 and user['order_count'] == 3
    assert user['return_rate'] == .5 and user['coupon_rate'] == 1 and user['recency'] == 14
    assert user['brand_loyalty'] == '无法计算'


@pytest.mark.parametrize('algorithm', ['kmeans', 'dbscan', 'hierarchical'])
def test_algorithms_cover_users_and_metrics_are_valid(algorithm):
    profiles = [{'one_id': f'U{i}', 'recency': i, 'frequency': i%4+1, 'monetary': (i//10+1)*1000+i,
                 'avg_order_amount': (i//10+1)*100, 'coupon_rate': (i%3)/3, 'return_rate': 0, 'browse_count': i*10} for i in range(30)]
    result = ClusterEngine().run(profiles, algorithm, 3, 1.8, 2)
    assert len(result['assignments']) == 30
    assert sum(c['count'] for c in result['clusters']) == 30
    if result['metrics']['silhouette'] is not None:
        assert -1 <= result['metrics']['silhouette'] <= 1
    assert len({key for c in result['clusters'] for key in c['user_ids']}) == 30


def test_dbscan_all_noise_has_no_fake_metrics():
    profiles = [{'one_id': f'U{i}', 'recency': i*20, 'frequency': i+1, 'monetary': 100**i, 'avg_order_amount': i*200, 'coupon_rate': None, 'return_rate': None, 'browse_count': i} for i in range(4)]
    result = ClusterEngine().run(profiles, 'dbscan', 2, .001, 3)
    assert result['metrics']['noise_count'] == 4
    assert result['metrics']['silhouette'] is None and result['metrics']['calinski_harabasz'] is None
