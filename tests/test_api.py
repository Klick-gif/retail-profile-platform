import io
import json
import sqlite3
from pathlib import Path

import httpx
import pandas as pd
import pytest


def test_dashboard_profiles_and_parameter_validation(client):
    d = client.get('/api/dashboard').json()
    assert d['metrics']['users'] == 24
    assert d['metrics']['net_gmv'] > 0
    assert d['snapshot']['reference_date'] == '2026-09-15'
    assert client.get('/api/profiles?page=0').status_code == 422
    assert client.get('/api/profiles?sort=invalid').status_code == 400
    assert client.get('/api/profiles/MISSING').status_code == 404
    result = client.get('/api/profiles?city=北京&page_size=5').json()
    assert result['total'] == 12 and len(result['items']) == 5
    assert all(p['city'] == '北京' for p in result['items'])
    assert client.get('/api/tags/INVALID/distribution').status_code == 400


@pytest.mark.parametrize(('field', 'values', 'expected'), [
    ('coupon_rate', [0.5, 0.5001, None], [('50%–50.005%', 1), ('50.005%–50.01%', 1), ('缺失', 1)]),
    ('return_rate', [0, 0, None], [('0.00%', 2), ('缺失', 1)]),
])
def test_rate_distribution_labels_preserve_range_and_missing(client, monkeypatch, field, values, expected):
    monkeypatch.setattr(client.app.state.data, 'profiles', [{field: value} for value in values])
    response = client.get(f'/api/tags/{field}/distribution').raise_for_status()
    assert response.json()['items'] == [{'name': label, 'value': count} for label, count in expected]


def test_csv_sample_import_and_cleaned_profile(client):
    sample = Path('data/upload_sample.csv').read_bytes()
    response = client.post('/api/data/import', data={'source': 'profile_upload'}, files={'file': ('sample.csv', sample, 'text/csv')})
    assert response.status_code == 200, response.text
    assert response.json()['quality']['duplicate_rows'] == 1
    assert response.json()['snapshot']['user_count'] == 29
    users = client.app.state.data.profiles
    imported = [p for p in users if p['feature_source'] == '导入汇总']
    assert len(imported) == 5
    assert next(p for p in imported if 'U4' in p['source_ids']['profile_upload'])['age'] is None
    assert client.get('/api/data/imports').json()[0]['rows'] == 6


def test_invalid_import_does_not_mutate_state(client):
    original = client.get('/api/health').json()['snapshot_id']
    response = client.post('/api/data/import', data={'source': 'online_mall'}, files={'file': ('bad.csv', b'name,other\na,b\n', 'text/csv')})
    assert response.status_code == 400
    assert client.get('/api/health').json()['snapshot_id'] == original
    assert not client.get('/api/data/imports').json()


def test_excel_and_sqlite_ingestion(client, tmp_path):
    frame = pd.DataFrame([{'user_id': 'excel-user', 'frequency': 3, 'monetary': 120}])
    stream = io.BytesIO()
    frame.to_excel(stream, index=False)
    r = client.post('/api/data/import', data={'source': 'profile_upload'}, files={'file': ('users.xlsx', stream.getvalue())})
    assert r.status_code == 200, r.text
    database = tmp_path / 'source.db'
    with sqlite3.connect(database) as conn:
        pd.DataFrame([{'user_id': 'sqlite-user', 'frequency': 4, 'monetary': 300}]).to_sql('users', conn, index=False)
    r = client.post('/api/data/sync/sqlite', data={'source': 'profile_upload', 'table': 'users'}, files={'file': ('input.db', database.read_bytes())})
    assert r.status_code == 200, r.text
    assert client.get('/api/health').json()['users'] == 26
    assert client.post('/api/data/sync/sqlite', data={'source': 'profile_upload', 'table': 'users;DROP TABLE users'}, files={'file': ('input.db', database.read_bytes())}).status_code == 400


def test_api_data_sync(client, monkeypatch):
    original = httpx.AsyncClient
    transport = httpx.MockTransport(lambda request: httpx.Response(200, json={'records': [{'user_id': 'api-user', 'frequency': 1, 'monetary': 90}]}))
    monkeypatch.setattr('routers.data_router.httpx.AsyncClient', lambda **kwargs: original(transport=transport, **kwargs))
    result = client.post('/api/data/sync/api', json={'source': 'profile_upload', 'url': 'https://example.test/data'})
    assert result.status_code == 200, result.text
    assert result.json()['import']['method'] == 'api'
    assert client.get('/api/health').json()['users'] == 25


def test_rules_combination_and_snapshot_stability(client):
    payload = {'name': '高消费', 'conditions': [{'field': 'monetary', 'op': 'gte', 'value': 500}, {'field': 'city', 'op': 'eq', 'value': '北京'}]}
    preview = client.post('/api/segments/rules/preview', json=payload).json()
    created = client.post('/api/segments/rules', json=payload).json()
    assert created['user_ids'] == preview['user_ids']
    assert created['summary']['count'] > 0
    client.post('/api/data/rebuild')
    assert client.get('/api/segments/' + created['id']).json()['stale'] is False
    payload['conditions'][0]['field'] = '__class__'
    assert client.post('/api/segments/rules', json=payload).status_code == 400
    payload['conditions'][0] = {'field': 'monetary', 'op': 'gte', 'value': 'not-a-number'}
    assert client.post('/api/segments/rules', json=payload).status_code == 400


@pytest.mark.parametrize('algorithm', ['kmeans', 'dbscan', 'hierarchical'])
def test_clustering_api(client, algorithm):
    response = client.post('/api/segments/cluster', json={'algorithm': algorithm, 'n_clusters': 3, 'eps': 2, 'min_samples': 2})
    assert response.status_code == 200, response.text
    groups = response.json()['groups']
    assert sum(g['summary']['count'] for g in groups) == 24
    assert len(client.get('/api/segments').json()) == len(groups)
    assert client.post('/api/segments/cluster', json={'n_clusters': 0}).status_code == 422


def test_template_versioning(client):
    values = {'name': '新策略', 'objective': '提高复购', 'conditions': [], 'channel': 'APP推送', 'content': 'hello', 'offer': '积分'}
    t = client.post('/api/marketing/templates', json=values).json()
    values['content'] = 'new content'
    changed = client.put('/api/marketing/templates/' + t['id'], json=values).json()
    assert changed['version'] == 2 and changed['history'][0]['content'] == 'hello'


def test_campaign_budget_reproducibility_and_outbox(client, campaign):
    assert campaign['target_count'] == 24
    assert campaign['group_counts'] == {'A': 12, 'B': 12}
    next_campaign = client.post('/api/marketing/campaigns', json={'name': '重复分组实验', 'template_id': campaign['template_id'], 'budget': 100, 'max_users': 24}).json()
    assert client.get('/api/marketing/campaigns/' + next_campaign['id']).json()['assignments'] == campaign['assignments']
    limited = client.post('/api/marketing/campaigns', json={'name': '预算限制', 'template_id': campaign['template_id'], 'budget': .3, 'cost_per_contact': .1}).json()
    assert limited['target_count'] * limited['cost_per_contact'] <= limited['budget'] + 1e-9
    assert client.get(f'/api/marketing/campaigns/{campaign["id"]}/outbox?format=csv').content.startswith(b'\xef\xbb\xbf')
    assert len(client.get(f'/api/marketing/campaigns/{campaign["id"]}/outbox').json()) == 24


def test_events_idempotency_funnel_and_atomic_validation(client, campaign):
    cid, uid = campaign['id'], next(iter(campaign['assignments']))
    url = f'/api/marketing/campaigns/{cid}/events'
    reached = {'event_id': 'r1', 'one_id': uid, 'type': 'reached', 'cost': 1}
    assert client.post(url, json={'events': [reached]}).json()['accepted'] == 1
    assert client.post(url, json={'events': [reached]}).json()['duplicates'] == 1
    assert client.post(url, json={'events': [{**reached, 'cost': 2}]}).status_code == 400
    # clicked would be valid but the subsequent paid event lacks ordered; no partial commit.
    bad = [{'event_id': 'c1', 'one_id': uid, 'type': 'clicked'}, {'event_id': 'p1', 'one_id': uid, 'type': 'paid', 'amount': 100}]
    assert client.post(url, json={'events': bad}).status_code == 400
    assert client.get('/api/analysis/' + cid).json()['event_count'] == 1
    assert client.post(url, json={'events': [{'event_id': 'x', 'one_id': 'stranger', 'type': 'reached'}]}).status_code == 400


def test_known_metrics_nps_and_real_simulation_separation(client, campaign):
    cid = campaign['id']
    user = next(uid for uid, variant in campaign['assignments'].items() if variant == 'B')
    events = [{'event_id': kind, 'one_id': user, 'type': kind, 'cost': 10 if kind == 'reached' else 0, 'amount': 100 if kind == 'paid' else 0} for kind in ['reached', 'clicked', 'ordered', 'paid']]
    events.append({'event_id': 'survey', 'one_id': user, 'type': 'survey', 'score': 9})
    assert client.post(f'/api/marketing/campaigns/{cid}/events', json={'events': events}).status_code == 200
    result = client.get('/api/analysis/' + cid).json()
    b = result['variants'][1]
    assert b['roi'] == 9 and b['conversion_rate'] == round(1/12, 4) and b['nps'] == 100
    assert result['ab']['p_value'] is None
    assert client.post(f'/api/marketing/campaigns/{cid}/simulate', json={'seed': 42}).status_code == 200
    assert client.get('/api/analysis/' + cid).json()['event_count'] == 5
    simulated = client.get('/api/analysis/' + cid + '?mode=simulated').json()
    assert simulated['event_count'] > 0 and simulated['mode'] == 'simulated'
    assert client.post(f'/api/marketing/campaigns/{cid}/simulate', json={}).status_code == 400


def test_no_campaign_events_are_not_reported_as_measured(client, campaign):
    r = client.get('/api/analysis/' + campaign['id']).json()
    assert not r['data_available'] and r['ab']['p_value'] is None
    assert all(v['roi'] is None and v['nps'] is None for v in r['variants'])


def test_profile_compare_and_system_settings(client):
    users = client.get('/api/profiles').json()['items'][:2]
    assert len(client.get('/api/profiles/compare?ids=' + ','.join(p['one_id'] for p in users)).json()) == 2
    assert client.put('/api/system/settings', json={'reference_date': 'invalid'}).status_code == 422
    r = client.put('/api/system/settings', json={'reference_date': '2026-10-30'})
    assert r.status_code == 200 and r.json()['resolved_reference_date'] == '2026-10-30'
    assert 'llm_api_key' not in json.dumps(r.json())
    assert client.get('/api/system/logs').json()


def test_local_stream_has_evidence_history_and_report(client):
    response = client.post('/api/llm/chat', json={'question': '总结当前用户画像与生命周期分布'})
    assert response.status_code == 200
    events = [json.loads(line[6:]) for line in response.text.splitlines() if line.startswith('data: ')]
    assert events[0]['type'] == 'meta' and events[0]['provider'] == 'local'
    assert events[-1]['type'] == 'done' and events[-1]['status'] == 'complete'
    answer = ''.join(e['content'] for e in events if e['type'] == 'delta')
    assert '24' in answer and '2026-09-15' in answer
    assert client.app.state.store.read('reports/vector_index.json')['vectors']
    assert client.get('/api/llm/history').json()[0]['answer'] == answer
    assert '用户画像' in client.get('/api/reports/preview').json()['markdown']


def test_paired_activity_retention_nps_and_order_lifts(client, campaign):
    rows = [{'one_id': uid, 'active_before': False, 'active_after': True, 'retained_before': False, 'retained_after': True,
             'nps_before': 5, 'nps_after': 9, 'orders_before': 1, 'orders_after': 2, 'amount_before': 100, 'amount_after': 300} for uid in campaign['assignments']]
    body = {'baseline_start': '2026-07-01', 'baseline_end': '2026-07-30', 'observation_start': '2026-08-01', 'observation_end': '2026-08-30',
            'retention_definition': '各窗口开始前已购买的同一用户，在30天窗口内再次购买视为留存；所有用户已完整随访', 'rows': rows}
    url = f'/api/analysis/{campaign["id"]}/measurements'
    assert client.post(url, json=body).status_code == 200
    result = client.get('/api/analysis/' + campaign['id']).json()['pre_post']
    for group in result['variants']:
        assert group['active_rate_lift'] == 1 and group['retention_rate_lift'] == 1
        assert group['nps_lift'] == 200 and group['avg_order_amount_lift'] == 50
        assert group['repeat_rate_lift'] == 1
    assert client.get('/api/analysis/' + campaign['id'] + '?mode=simulated').json()['pre_post'] is None
    body['rows'] = rows[:-1]
    assert client.post(url, json=body).status_code == 400
    body['rows'] = rows
    body['baseline_end'] = '2026-08-15'
    assert client.post(url, json=body).status_code == 400
