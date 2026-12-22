import io
import xml.etree.ElementTree as ET
from zipfile import ZipFile

from docx import Document


def test_pdf_export_has_complete_pdf_payload(client):
    response = client.get('/api/reports/export?format=pdf')
    assert response.status_code == 200
    assert response.headers['content-type'] == 'application/pdf'
    assert response.content.startswith(b'%PDF-') and response.content.rstrip().endswith(b'%%EOF')
    assert 'retail_report.pdf' in response.headers['content-disposition']


def test_word_export_contains_current_data_and_clean_title(client):
    response = client.get('/api/reports/export?format=docx')
    assert response.status_code == 200
    with ZipFile(io.BytesIO(response.content)) as archive:
        document = ET.fromstring(archive.read('word/document.xml'))
        styles = ET.fromstring(archive.read('word/styles.xml'))
        namespace = {'w': 'http://schemas.openxmlformats.org/wordprocessingml/2006/main'}
        text = ''.join(element.text or '' for element in document.findall('.//w:t', namespace))
        assert '24' in text and '2026-09-15' in text and '用户画像' in text
        assert styles.findall('.//w:pBdr', namespace) == []
        assert document.findall('.//w:pgSz', namespace)


def test_campaign_exports_include_ab_statistics(client, campaign):
    events = []
    for variant, paid in [('A', 5), ('B', 7)]:
        users = [uid for uid, group in campaign['assignments'].items() if group == variant]
        for uid in users[:paid]:
            events.extend(
                {'event_id': f'{uid}-{kind}', 'one_id': uid, 'type': kind, 'amount': 100 if kind == 'paid' else 0}
                for kind in ('reached', 'clicked', 'ordered', 'paid')
            )
    cid = campaign['id']
    client.post(f'/api/marketing/campaigns/{cid}/events', json={'events': events}).raise_for_status()
    result = client.get(f'/api/analysis/{cid}').raise_for_status().json()
    expected = [
        '绝对转化提升 16.67 个百分点',
        '相对转化提升 40.00%',
        '双侧两比例 z 检验 p 值 0.414216',
    ]
    for group in result['variants']:
        lo, hi = group['conversion_ci95']
        expected.append(f'{group["variant"]} 组 ITT 转化率 {group["conversion_rate"]:.2%}，Wilson 95% 置信区间 {lo:.2%}–{hi:.2%}')
    markdown = client.get(f'/api/reports/export?format=md&campaign_id={cid}').raise_for_status().text
    word = client.get(f'/api/reports/export?format=docx&campaign_id={cid}').raise_for_status()
    word_text = '\n'.join(p.text for p in Document(io.BytesIO(word.content)).paragraphs)
    for fragment in expected:
        assert fragment in markdown
        assert fragment in word_text


def test_campaign_export_marks_ab_metrics_missing_without_events(client, campaign):
    response = client.get('/api/reports/export', params={'format': 'md', 'campaign_id': campaign['id']})
    report = response.raise_for_status().text
    assert report.count('Wilson 95% 置信区间 无法计算') == 2
    assert '绝对转化提升 无法计算，相对转化提升 无法计算' in report
    assert '双侧两比例 z 检验 p 值 暂无事件，无法计算' in report
