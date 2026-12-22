from pathlib import Path

import pandas as pd
import pytest
from fastapi.testclient import TestClient

from config import Settings
from main import create_app


@pytest.fixture
def client(tmp_path):
    source = tmp_path / 'input'
    source.mkdir()
    members, orders = [], []
    for i in range(1, 25):
        members.append({'user_id': f'M{i}', 'phone': f'1380000{i:04d}', 'member_no': f'MEM{i}', 'gender': '女' if i%2 else 'M',
                        'age': 20+i, 'city': '上海' if i%2 else '北京', 'occupation': '教师', 'income_level': '中',
                        'register_time': '2025-01-01', 'member_level': '普通会员', 'points': i*10, 'data_update_time': '2026-09-15'})
        for j in range(1, i%5+2):
            orders.append({'order_id': f'O{i}-{j}', 'user_id': f'O{i}', 'phone': f'1380000{i:04d}', 'platform_account': f'account{i}',
                           'gender': 'F', 'age': 20+i, 'city': '上海', 'order_time': f'2026-09-{j:02d} 12:00:00', 'amount': 20*i+j,
                           'quantity': 1, 'category': '食品生鲜' if i%2 else '美妆个护', 'payment_method': '微信支付',
                           'coupon_used': '是' if i%2 else '否', 'is_return': '否'})
    pd.DataFrame(members).to_csv(source / 'member_system.csv', index=False)
    pd.DataFrame(orders).to_csv(source / 'online_mall.csv', index=False)
    settings = Settings(data_dir=tmp_path / 'output', source_dir=source, reference_date='2026-09-15', llm_enabled=False, llm_api_key='')
    with TestClient(create_app(settings)) as test_client:
        yield test_client


@pytest.fixture
def campaign(client):
    template = client.post('/api/marketing/templates', json={'name': '全量实验', 'objective': '测试新文案', 'conditions': [], 'channel': 'APP推送', 'content': '{category}专属权益', 'offer': '积分双倍'}).json()
    response = client.post('/api/marketing/campaigns', json={'name': '全量A/B', 'template_id': template['id'], 'budget': 100, 'max_users': 24})
    assert response.status_code == 200, response.text
    return client.get('/api/marketing/campaigns/' + response.json()['id']).json()
