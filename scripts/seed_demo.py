"""Create explicit demonstration artifacts without altering source data or faking real events."""
import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from fastapi.testclient import TestClient
from main import app


def seed(app=app):
    with TestClient(app) as client:
        existing = client.get('/api/segments').json()
        if not any(g['type'] == 'kmeans' and not g['stale'] for g in existing):
            client.post('/api/segments/cluster', json={'name': '初始用户价值分群', 'algorithm': 'kmeans', 'n_clusters': 4}).raise_for_status()
        for label in ('高价值用户', '中价值用户', '低价值用户'):
            if not any(g['name'] == label for g in existing):
                client.post('/api/segments/rules', json={'name': label, 'conditions': [{'field': 'value_group', 'op': 'eq', 'value': label}]}).raise_for_status()
        campaigns = client.get('/api/marketing/campaigns').json()
        campaign = next((c for c in campaigns if c['name'] == '演示 高价值会员权益 A/B'), None)
        if not campaign:
            response = client.post('/api/marketing/campaigns', json={'name': '演示 高价值会员权益 A/B', 'template_id': 'vip', 'channel': 'APP推送', 'budget': 300, 'max_users': 500})
            response.raise_for_status()
            campaign = response.json()
        simulation = client.get(f'/api/analysis/{campaign["id"]}?mode=simulated').json()
        if not simulation['event_count']:
            client.post(f'/api/marketing/campaigns/{campaign["id"]}/simulate', json={'seed': 42}).raise_for_status()
        print(json.dumps({'campaign_id': campaign['id'], 'mode': 'simulated', 'note': '演示事件与实测事件隔离，原始CSV未修改'}, ensure_ascii=False))


if __name__ == '__main__':
    seed()
