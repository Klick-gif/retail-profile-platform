import warnings

import numpy as np
from sklearn.cluster import AgglomerativeClustering, DBSCAN, KMeans
from sklearn.impute import SimpleImputer
from sklearn.metrics import calinski_harabasz_score, silhouette_score
from sklearn.preprocessing import StandardScaler

FEATURES = ['recency', 'frequency', 'monetary', 'avg_order_amount', 'coupon_rate', 'return_rate', 'browse_count']


class ClusterEngine:
    def run(self, profiles, algorithm='kmeans', n_clusters=4, eps=1.1, min_samples=8):
        if len(profiles) < 3:
            raise ValueError('聚类至少需要 3 个用户')
        if algorithm != 'dbscan' and n_clusters >= len(profiles):
            raise ValueError('聚类数必须小于用户数')
        if algorithm == 'hierarchical' and len(profiles) > 10000:
            raise ValueError('层次聚类最多处理 10000 个用户，请使用 K-Means')
        matrix = np.array([[np.nan if p.get(k) is None else p[k] for k in FEATURES] for p in profiles], dtype=float)
        # Unknown recency remains distinct from the most recent purchasers.
        finite_recency = matrix[:, 0][np.isfinite(matrix[:, 0])]
        matrix[np.isnan(matrix[:, 0]), 0] = (float(finite_recency.max()) + 30) if len(finite_recency) else 365
        for i, key in enumerate(FEATURES):
            if key in {'frequency', 'monetary', 'avg_order_amount', 'browse_count'}:
                matrix[:, i] = np.log1p(np.maximum(matrix[:, i], 0))
        matrix = SimpleImputer(strategy='median', keep_empty_features=True).fit_transform(matrix)
        scaler = StandardScaler()
        X = scaler.fit_transform(matrix)
        if algorithm == 'kmeans':
            model = KMeans(n_clusters=n_clusters, random_state=42, n_init=10)
        elif algorithm == 'dbscan':
            model = DBSCAN(eps=eps, min_samples=min_samples)
        elif algorithm == 'hierarchical':
            model = AgglomerativeClustering(n_clusters=n_clusters)
        else:
            raise ValueError('不支持的聚类算法')
        with warnings.catch_warnings():
            warnings.simplefilter('ignore')
            labels = model.fit_predict(X)
        mask = labels != -1
        valid_labels = labels[mask]
        count = len(set(valid_labels))
        silhouette = ch = None
        if 1 < count < int(mask.sum()):
            silhouette = round(float(silhouette_score(X[mask], valid_labels, sample_size=min(2000, int(mask.sum())), random_state=42)), 4)
            ch = round(float(calinski_harabasz_score(X[mask], valid_labels)), 2)
        clusters = []
        for label in sorted(set(labels.tolist())):
            members = [p for p, value in zip(profiles, labels) if value == label]
            summary = {k: round(float(np.mean([p[k] for p in members if p.get(k) is not None])), 2) if any(p.get(k) is not None for p in members) else None for k in FEATURES}
            name = '噪声用户' if label == -1 else ('高价值' if summary['monetary'] > np.median([p['monetary'] for p in profiles]) else '潜力') + ('活跃群' if summary['recency'] is not None and summary['recency'] <= 30 else '待唤醒群')
            clusters.append({'label': label, 'name': name, 'count': len(members), 'summary': summary, 'user_ids': [p['one_id'] for p in members]})
        return {'algorithm': algorithm, 'parameters': {'n_clusters': n_clusters, 'eps': eps, 'min_samples': min_samples},
                'features': FEATURES, 'feature_weights': {key: (1.0 if scale > 0 and var > 0 else 0.0) for key, scale, var in zip(FEATURES, scaler.scale_, scaler.var_)},
                'preprocessing': '计数与金额 log1p；缺失中位数；未购 recency 超出最大值30天；标准化；等权',
                'metrics': {'silhouette': silhouette, 'calinski_harabasz': ch, 'cluster_count': count,
                            'noise_count': int((labels == -1).sum()), 'coverage': round(float(mask.mean()), 4),
                            'note': '指标排除 DBSCAN 噪声；有效分群不足2个时不计算。轮廓系数使用固定种子最多2000个用户。'},
                'clusters': clusters, 'assignments': {p['one_id']: int(label) for p, label in zip(profiles, labels)}}
