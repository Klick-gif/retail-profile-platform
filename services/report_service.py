import io
from html import escape

from services.storage import now


def _format_percent(value):
    return f'{value:.2%}' if value is not None else '无法计算'


class ReportService:
    def __init__(self, data, profiles, segments, marketing, analysis, llm, store):
        self.data, self.profiles, self.segments, self.marketing, self.analysis, self.llm, self.store = data, profiles, segments, marketing, analysis, llm, store

    def sections(self, campaign_id=None, mode='real', narrative=None):
        d = self.profiles.dashboard()
        s = self.data.snapshot
        m = d['metrics']
        blocks = [('数据范围与结论', f'观察日为 {s["reference_date"]}，报告生成时间 {now()}。当前共有 {m["users"]:,} 位用户，净消费额 {m["net_gmv"]:,.2f} 元，有效消费订单 {m["orders"]:,} 笔，客单价 {m["avg_order_amount"]:,.2f} 元。'),
                  ('多源数据质量', f'原始 {s["input_rows"]:,} 行，清洗保留 {s["clean_rows"]:,} 行，删除重复 {s["duplicate_rows"]:,} 行，隔离无效 {s["rejected_rows"]:,} 行。跨渠道用户 {s["cross_channel_users"]:,} 位。One-ID 使用明确身份字段，不通过用户编号后缀推测身份。'),
                  ('用户画像与分层', '生命周期：' + '，'.join(f'{r["name"]} {r["value"]} 位' for r in d['lifecycle']) + '。价值分层：' + '，'.join(f'{r["name"]} {r["value"]} 位' for r in d['value_groups']) + '。'),
                  ('用户分群', '已保存分群 ' + str(len(self.segments.list())) + ' 个。算法分群使用 RFM、客单价、用券、退货与浏览特征，先对金额计数作 log1p，再处理缺失并标准化。规则分群支持 AND 与 OR 组合，保存成员快照。'),
                  ('营销策略建议', '新客采用首单引导，高价值用户采用会员权益维护，沉睡与流失用户采用不同强度的唤醒策略。所有本地投放任务生成出站队列，接入真实渠道服务前不发送消息。')]
        if campaign_id:
            a = self.analysis.evaluate(campaign_id, mode)
            campaign = self.marketing.campaign(campaign_id)
            lines = [f'活动 {campaign["name"]}；数据模式 {"模拟演示" if mode == "simulated" else "实测"}；事件 {a["event_count"]} 条。']
            ab_lines = []
            for v in a['variants']:
                lines.append(f'{v["variant"]}组：目标 {v["target"]} 人，触达 {v["reached"]} 人，点击 {v["clicked"]} 人，支付 {v["paid"]} 人，收入 {v["revenue"]:.2f} 元，成本 {v["cost"]:.2f} 元，ROI {v["roi"] if v["roi"] is not None else "无法计算"}。')
                interval = v['conversion_ci95']
                interval_text = '–'.join(_format_percent(bound) for bound in interval) if interval is not None else '无法计算'
                ab_lines.append(f'{v["variant"]} 组 ITT 转化率 {_format_percent(v["conversion_rate"])}，Wilson 95% 置信区间 {interval_text}。')
            lines += a['recommendations']
            blocks.append(('营销效果评估', '\n'.join(lines)))
            ab = a['ab']
            absolute = ab['absolute_uplift']
            absolute_text = f'{absolute * 100:.2f} 个百分点' if absolute is not None else '无法计算'
            ab_lines.append(f'B 组相对 A 组的绝对转化提升 {absolute_text}，相对转化提升 {_format_percent(ab["relative_uplift"])}。')
            p_value = ab['p_value']
            if p_value is None:
                p_text = '样本不足，无法计算' if a['data_available'] else '暂无事件，无法计算'
            else:
                p_text = '< 0.000001' if p_value == 0 else f'{p_value:.6f}'
            ab_lines.append(f'双侧两比例 z 检验 p 值 {p_text}。')
            blocks.append(('A/B 转化检验', '\n'.join(ab_lines)))
            if a.get('pre_post'):
                pre_post = a['pre_post']
                summary = [f'前测窗口 {"至".join(pre_post["baseline"])}；后测窗口 {"至".join(pre_post["observation"])}。', pre_post['retention_definition']]
                for v in pre_post['variants']:
                    summary.append(f'{v["variant"]}组：活跃率变化 {v["active_rate_lift"]}，留存率变化 {v["retention_rate_lift"]}，NPS变化 {v["nps_lift"]} 分，客单价变化 {v["avg_order_amount_lift"]} 元，复购率变化 {v["repeat_rate_lift"]}。')
                summary.append(pre_post['note'])
                blocks.append(('同窗口前后测', '\n'.join(summary)))
        else:
            blocks.append(('营销效果评估', f'已创建 {len(self.marketing.campaigns())} 个活动。请在效果分析页选择活动后导出单活动评估。没有实测事件时不报告实测营销ROI。'))
        if narrative:
            blocks.append(('智能分析', narrative))
        blocks.append(('指标口径与数据限制', '净消费排除已退货及退货状态未知订单。价格与促销敏感度是用券比例代理。没有品牌与上新字段，不能计算品牌忠诚度与新品尝试度。NPS需0至10分独立调研。留存与活跃提升需要同窗口基线及随访数据。A/B转化以固定分组目标人数为分母，满足样本条件才报告双侧检验。'))
        return blocks

    def markdown(self, **kwargs):
        return '# 新零售用户画像与营销分析报告\n\n' + '\n\n'.join(f'## {title}\n\n{text}' for title, text in self.sections(**kwargs))

    def export(self, fmt, **kwargs):
        sections = self.sections(**kwargs)
        campaign_report = bool(kwargs.get('campaign_id'))
        stream = io.BytesIO()
        if fmt == 'pdf':
            from reportlab.lib import colors
            from reportlab.lib.enums import TA_LEFT
            from reportlab.lib.styles import ParagraphStyle
            from reportlab.lib.pagesizes import A4
            from reportlab.pdfbase import pdfmetrics
            from reportlab.pdfbase.cidfonts import UnicodeCIDFont
            from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer
            pdfmetrics.registerFont(UnicodeCIDFont('STSong-Light'))
            doc = SimpleDocTemplate(stream, pagesize=A4, leftMargin=48, rightMargin=48, topMargin=46, bottomMargin=48,
                                    title='新零售用户画像与营销分析报告', author='零售镜像')
            body = ParagraphStyle('body', fontName='STSong-Light', fontSize=10.5,
                                  leading=16 if campaign_report else 18, spaceAfter=5 if campaign_report else 9,
                                  wordWrap='CJK', alignment=TA_LEFT)
            heading = ParagraphStyle('heading', parent=body, fontSize=13, leading=20,
                                     spaceBefore=10 if campaign_report else 13, spaceAfter=5 if campaign_report else 7,
                                     keepWithNext=True)
            title_style = ParagraphStyle('title', parent=body, fontSize=20, leading=29, spaceAfter=16)
            flow = [Paragraph('新零售用户画像与营销分析报告', title_style), Spacer(1, 3)]
            for title, text in sections:
                flow.append(Paragraph(escape(title), heading))
                flow.extend(Paragraph(escape(line), body) for line in text.split('\n') if line)
            def footer(canvas, _):
                canvas.setFont('STSong-Light', 9)
                canvas.setFillColor(colors.HexColor('#666666'))
                canvas.drawString(48, 28, '零售镜像  数据观察日 ' + self.data.snapshot['reference_date'])
                canvas.drawRightString(A4[0]-48, 28, str(canvas.getPageNumber()))
            doc.build(flow, onFirstPage=footer, onLaterPages=footer)
        elif fmt == 'docx':
            from docx import Document
            from docx.shared import Pt, Inches, RGBColor
            from docx.oxml import OxmlElement
            from docx.oxml.ns import qn
            document = Document()
            section = document.sections[0]
            section.page_width, section.page_height = Inches(8.2677), Inches(11.6929)
            section.top_margin = section.bottom_margin = Inches(.7)
            section.left_margin = section.right_margin = Inches(.75)
            for name in ('Normal', 'Title', 'Heading 1', 'Heading 2'):
                style = document.styles[name]
                style.font.name = 'Microsoft YaHei'
                style._element.get_or_add_rPr().rFonts.set(qn('w:eastAsia'), '微软雅黑')
                style.font.color.rgb = RGBColor(0, 0, 0)
                style.paragraph_format.line_spacing = 1.25
                snap = OxmlElement('w:snapToGrid')
                snap.set(qn('w:val'), '0')
                style.element.get_or_add_pPr().append(snap)
            # Some default Word templates carry a blue Title border and a line grid.
            for border in list(document.styles.element.iter(qn('w:pBdr'))):
                border.getparent().remove(border)
            grid = section._sectPr.find(qn('w:docGrid'))
            if grid is not None:
                section._sectPr.remove(grid)
            document.styles['Normal'].font.size = Pt(10.5)
            document.styles['Normal'].paragraph_format.line_spacing = 1.25 if campaign_report else 1.35
            document.styles['Normal'].paragraph_format.space_after = Pt(4 if campaign_report else 7)
            document.styles['Title'].font.size = Pt(21)
            document.styles['Title'].paragraph_format.space_after = Pt(17)
            for name in ('Heading 1', 'Heading 2'):
                document.styles[name].font.size = Pt(13)
                document.styles[name].paragraph_format.space_before = Pt(9 if campaign_report else 12)
                document.styles[name].paragraph_format.space_after = Pt(4 if campaign_report else 6)
            document.add_paragraph('新零售用户画像与营销分析报告', style='Title')
            for title, text in sections:
                document.add_heading(title, level=1)
                for line in text.split('\n'):
                    document.add_paragraph(line)
            footer = section.footer.paragraphs[0]
            footer.text = '零售镜像  数据观察日 ' + self.data.snapshot['reference_date'] + '    '
            field = OxmlElement('w:fldSimple')
            field.set(qn('w:instr'), 'PAGE')
            footer._p.append(field)
            document.save(stream)
        else:
            raise ValueError('不支持的报告格式')
        return stream.getvalue()
