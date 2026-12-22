"""Reproducible local latency and 100k-row ingestion measurements."""
import json
import statistics
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import pandas as pd
from fastapi.testclient import TestClient
from main import app
from engines.data_cleaner import DataCleaner


def benchmark():
    start = time.perf_counter()
    with TestClient(app) as client:
        startup = time.perf_counter() - start
        results = []
        for url in ('/api/health', '/api/dashboard', '/api/profiles?page_size=20', '/api/tags', '/api/segments'):
            samples = []
            for _ in range(20):
                t = time.perf_counter()
                response = client.get(url)
                response.raise_for_status()
                samples.append((time.perf_counter()-t)*1000)
            results.append({'path': url, 'runs': 20, 'median_ms': round(statistics.median(samples), 2), 'p95_ms': round(sorted(samples)[18], 2)})
        user_count = client.get('/api/health').json()['users']
    frame = pd.DataFrame({'user_id': [f'load-{i}' for i in range(100000)], 'frequency': [5]*100000, 'monetary': [200]*100000})
    t = time.perf_counter()
    rows, report = DataCleaner().clean(frame, 'profile_upload')
    elapsed = time.perf_counter()-t
    result = {'environment': sys.version, 'users': user_count, 'startup_seconds': round(startup, 3), 'api': results,
              'cleaning': {'input_rows': len(frame), 'output_rows': len(rows), 'seconds': round(elapsed, 3), 'rows_per_second': round(len(frame)/elapsed)},
              'scope': '单进程本机 TestClient，非网络并发压力测试；性能值仅适用于当前机器'}
    Path('artifacts').mkdir(exist_ok=True)
    Path('artifacts/benchmark.json').write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding='utf-8')
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == '__main__':
    benchmark()
