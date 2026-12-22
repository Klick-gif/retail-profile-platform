import io
import hashlib
import json
from zipfile import BadZipFile
from pathlib import Path
from uuid import uuid4

import pandas as pd

from engines.data_cleaner import DataCleaner, REQUIRED, SOURCE_NAMES
from engines.tag_engine import TagEngine
from services.storage import now


def read_table(content, filename):
    suffix = Path(filename).suffix.lower()
    if suffix == '.csv':
        for encoding in ('utf-8-sig', 'gb18030'):
            try:
                return pd.read_csv(io.BytesIO(content), encoding=encoding, dtype=str, keep_default_na=False)
            except UnicodeDecodeError:
                continue
        raise ValueError('CSV 编码必须为 UTF-8 或 GB18030')
    if suffix in {'.xlsx', '.xlsm'}:
        try:
            return pd.read_excel(io.BytesIO(content), dtype=str, keep_default_na=False)
        except (ValueError, BadZipFile, KeyError, IndexError) as exc:
            raise ValueError('Excel 文件无法读取，请上传有效的 xlsx/xlsm 文件') from exc
    raise ValueError('支持 CSV 和 Excel xlsx/xlsm 文件')


class DataService:
    def __init__(self, settings, store):
        self.settings, self.store = settings, store
        self.cleaner, self.tags = DataCleaner(), TagEngine()
        self.sources, self.profiles, self.snapshot = {}, [], {}

    def bootstrap(self):
        self.rebuild()

    def frames(self, extra=None):
        frames = {}
        disabled = self.store.read('state/source_settings.json', {})
        for source in REQUIRED:
            if disabled.get(source, {}).get('enabled') is False:
                continue
            pieces = []
            original = self.settings.source_dir / f'{source}.csv'
            if original.exists():
                pieces.append(read_table(original.read_bytes(), original.name))
            for item in self.store.read('state/imports.json', []):
                if item['source'] == source:
                    pieces.append(read_table((self.store.root / item['path']).read_bytes(), item['filename']))
            if extra and extra[0] == source:
                pieces.append(extra[1])
            if pieces:
                frames[source] = pd.concat(pieces, ignore_index=True)
        return frames

    def rebuild(self):
        with self.store.lock:
            sources, reports = {}, []
            for source, frame in self.frames().items():
                sources[source], report = self.cleaner.clean(frame, source)
                reports.append(report)
            mapping, merged = self.cleaner.resolve(sources, self.store.read('state/identity.json', {}))
            runtime = self.store.read('state/settings.json', {})
            profiles, reference, thresholds = self.tags.build(sources, runtime.get('reference_date', self.settings.reference_date))
            snapshot_id = hashlib.sha256(json.dumps([reference, profiles], ensure_ascii=False, sort_keys=True).encode()).hexdigest()[:12]
            snapshot = {'id': snapshot_id, 'built_at': now(), 'reference_date': reference,
                        'user_count': len(profiles), 'sources': reports, 'thresholds': thresholds,
                        'input_rows': sum(r['input_rows'] for r in reports), 'clean_rows': sum(r['clean_rows'] for r in reports),
                        'duplicate_rows': sum(r['duplicate_rows'] for r in reports), 'rejected_rows': sum(r['rejected_rows'] for r in reports),
                        'cross_channel_users': sum(len(p['channels']) > 1 for p in profiles), 'identity_merges': merged}
            for source, rows in sources.items():
                self.store.write(f'cleaned/{source}.json', rows)
            self.store.write('state/identity.json', mapping)
            self.store.write('profiles/users.json', profiles)
            self.store.write('reports/quality.json', snapshot)
            self.sources, self.profiles, self.snapshot = sources, profiles, snapshot
            self.store.log('rebuild', f'生成 {len(profiles)} 个画像；观察日 {reference}')
            return snapshot

    def import_frame(self, source, frame, filename, method='file'):
        if source not in REQUIRED:
            raise ValueError('未知数据源')
        frame.columns = [str(c).strip().lstrip('\ufeff') for c in frame.columns]
        rows, report = self.cleaner.clean(frame, source)
        if not rows:
            raise ValueError('没有可用记录，请检查字段、日期、金额和身份标识')
        with self.store.lock:
            imports = self.store.read('state/imports.json', [])
            import_id = uuid4().hex[:12]
            path = f'raw/{source}_{import_id}.csv'
            # Persist a normalized UTF-8 CSV while preserving the supplied original values.
            frame.to_csv(self.store.root / path, index=False, encoding='utf-8-sig')
            item = {'id': import_id, 'source': source, 'filename': Path(filename).stem + '.csv', 'display_name': Path(filename).name,
                    'path': path, 'rows': len(frame), 'method': method, 'created_at': now()}
            self.store.write('state/imports.json', imports + [item])
            try:
                snapshot = self.rebuild()
            except Exception:
                self.store.write('state/imports.json', imports)
                (self.store.root / path).unlink(missing_ok=True)
                raise
            self.store.log('import', f'{SOURCE_NAMES[source]} 导入 {len(frame)} 行，方式 {method}')
            return {'import': item, 'quality': report, 'snapshot': snapshot}

    def overview(self):
        configs = self.store.read('state/source_settings.json', {})
        reports = {r['source']: r for r in self.snapshot.get('sources', [])}
        return [{'source': key, 'name': name, 'enabled': configs.get(key, {}).get('enabled', True),
                 'description': configs.get(key, {}).get('description', ''), 'required_fields': sorted(REQUIRED[key]),
                 **reports.get(key, {'input_rows': 0, 'clean_rows': 0, 'quality_score': 0})} for key, name in SOURCE_NAMES.items()]

