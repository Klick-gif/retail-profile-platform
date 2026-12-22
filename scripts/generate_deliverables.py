"""Export current evidence into engineering reports and a machine-readable API contract."""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from fastapi.testclient import TestClient
from main import app


def generate():
    out = Path('docs/reports')
    out.mkdir(parents=True, exist_ok=True)
    with TestClient(app) as client:
        dashboard = client.get('/api/dashboard').json()
        quality = dashboard['snapshot']
        (out / '数据质量报告.json').write_text(json.dumps(quality, ensure_ascii=False, indent=2), encoding='utf-8')
        lines = ['# 多源数据整合与质量报告', '', f'观察日：{quality["reference_date"]}。原始数据文件保持不变。', '',
                 '| 数据源 | 原始行 | 保留行 | 重复行 | 隔离行 |', '| --- | ---: | ---: | ---: | ---: |']
        lines += [f'| {s["name"]} | {s["input_rows"]} | {s["clean_rows"]} | {s["duplicate_rows"]} | {s["rejected_rows"]} |' for s in quality['sources']]
        lines += ['', f'合计 {quality["input_rows"]:,} 行，保留 {quality["clean_rows"]:,} 行；统一用户 {quality["user_count"]:,} 位，跨渠道用户 {quality["cross_channel_users"]:,} 位。', '',
                  '金额中的¥、￥、元与千位逗号先标准化。缺失、非有限或负金额隔离；异常高金额保留并标记。年龄无效留空，不假设年龄。明确共享标识用于归并；身份编号末尾相同不是归并证据。', '', '## 异常检查', '']
        for source in quality['sources']:
            lines += [f'### {source["name"]}', '', '、'.join(f'{k}：{v}' for k,v in source['issues'].items()) or '无异常标记', '']
        (out / '数据质量报告.md').write_text('\n'.join(lines), encoding='utf-8')
        tags = client.get('/api/tags').json()
        tag_lines = ['# 用户画像标签计算方案', '', '先整合One-ID，后按观察日计算。标签随数据导入和手动重建更新。', '', '| 层级 | 标签 | 计算口径 | 有效覆盖 | 聚类选用 |', '| --- | --- | --- | ---: | --- |']
        tag_lines += [f'| {t["group"]} | {t["label"]} | {t["formula"]} | {t["coverage"]:.1%} | {"等权" if t["selected_for_clustering"] else "否"} |' for t in tags]
        tag_lines += ['', '聚类使用标准化后的等权特征；覆盖、不同值数和方差作为筛选依据。品牌和新品标签缺失原始字段，不进入聚类。', '', '高频与高客单阈值使用有效消费者中位数。RFM分层使用频次、金额和反向新近度百分位的平均值。']
        (out / '标签体系与计算方案.md').write_text('\n'.join(tag_lines), encoding='utf-8')
        groups = client.get('/api/segments').json()
        group_lines = ['# 用户分群分析报告', '', '特征为recency、frequency、monetary、avg_order_amount、coupon_rate、return_rate、browse_count。金额与计数取log1p，再缺失填补、标准化。K-Means固定种子42。DBSCAN噪声标签为-1。', '',
                       '| 分群 | 方法 | 人数 | 平均净消费 | 平均频次 |', '| --- | --- | ---: | ---: | ---: |']
        group_lines += [f'| {s["name"]} | {s["type"]} | {s["summary"]["count"]} | {s["summary"]["avg_monetary"]:.2f} | {s["summary"]["avg_frequency"]:.2f} |' for s in groups]
        seen = set()
        for group in groups:
            if group.get('run_id') and group['run_id'] not in seen:
                seen.add(group['run_id'])
                group_lines += ['', f'{group["type"]} 任务 {group["run_id"]}：轮廓系数 {group["metrics"]["silhouette"]}，CH指数 {group["metrics"]["calinski_harabasz"]}，噪声 {group["metrics"]["noise_count"]} 位。']
        group_lines += ['', '算法名称根据群均消费和新近度自动解释，是描述性分群。轮廓系数与CH指数不能证明营销因果收益。已保存成员用于复现实验，画像变化后需刷新规则或重新运行算法。']
        (out / '用户分群分析报告.md').write_text('\n'.join(group_lines), encoding='utf-8')
        campaigns = client.get('/api/marketing/campaigns').json()
        assessment = ['# 营销效果分析报告', '', '真实营销事件与模拟演示事件独立存储、独立评估。项目提供的原始文件没有营销触达和点击数据。', '']
        for campaign in campaigns:
            for mode in ('real', 'simulated'):
                result = client.get(f'/api/analysis/{campaign["id"]}?mode={mode}').json()
                assessment += [f'## {campaign["name"]} {"实测" if mode == "real" else "模拟演示"}', '', f'事件数 {result["event_count"]}。', '', '| 组别 | 目标人数 | 触达 | 点击 | 支付 | 收入 | 成本 | ROI |', '| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |']
                assessment += [f'| {v["variant"]} | {v["target"]} | {v["reached"]} | {v["clicked"]} | {v["paid"]} | {v["revenue"]:.2f} | {v["cost"]:.2f} | {v["roi"] if v["roi"] is not None else "无法计算"} |' for v in result['variants']]
                assessment += ['', '；'.join(result['recommendations']), '', f'A/B绝对提升 {result["ab"]["absolute_uplift"]}；p值 {result["ab"]["p_value"]}。', '']
        (out / '营销效果分析报告.md').write_text('\n'.join(assessment), encoding='utf-8')
        (out / '综合分析报告.md').write_text(client.get('/api/reports/preview').json()['markdown'], encoding='utf-8')
        for fmt in ('pdf', 'docx'):
            response = client.get('/api/reports/export', params={'format': fmt})
            response.raise_for_status()
            (out / f'综合分析报告.{fmt}').write_bytes(response.content)
        (Path('docs') / 'openapi.json').write_text(json.dumps(client.get('/openapi.json').json(), ensure_ascii=False, indent=2), encoding='utf-8')
        print(json.dumps({'output': str(out.resolve()), 'users': quality['user_count'], 'segments': len(groups), 'campaigns': len(campaigns)}, ensure_ascii=False))


if __name__ == '__main__':
    generate()
