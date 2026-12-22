from typing import Literal

from fastapi import APIRouter, Request
from fastapi.responses import Response

from routers.schemas import MeasurementRequest

router = APIRouter(prefix='/api', tags=['效果评估与报告'])


@router.get('/analysis/{cid}')
def evaluate(cid: str, request: Request, mode: Literal['real', 'simulated'] = 'real'):
    return request.app.state.analysis.evaluate(cid, mode)


@router.post('/analysis/{cid}/measurements')
def measurements(cid: str, values: MeasurementRequest, request: Request, mode: Literal['real', 'simulated'] = 'real'):
    return request.app.state.analysis.save_measurements(cid, values.model_dump(mode='json'), mode)


@router.get('/reports/preview')
def preview(request: Request, campaign_id: str | None = None, mode: Literal['real', 'simulated'] = 'real'):
    return {'markdown': request.app.state.reports.markdown(campaign_id=campaign_id, mode=mode)}


@router.get('/reports/export')
def export(request: Request, format: Literal['pdf', 'docx', 'md'] = 'pdf', campaign_id: str | None = None, mode: Literal['real', 'simulated'] = 'real', conversation_id: str | None = None):
    narrative = None
    if conversation_id:
        conversation = next((c for c in request.app.state.store.read('state/conversations.json', []) if c['id'] == conversation_id and c['status'] == 'complete'), None)
        if not conversation:
            raise KeyError('完整的智能分析记录不存在')
        narrative = f'分析方式：{conversation["provider"]}\n' + conversation['answer']
    kwargs = {'campaign_id': campaign_id, 'mode': mode, 'narrative': narrative}
    if format == 'md':
        content, media = request.app.state.reports.markdown(**kwargs).encode(), 'text/markdown'
    else:
        content = request.app.state.reports.export(format, **kwargs)
        media = 'application/pdf' if format == 'pdf' else 'application/vnd.openxmlformats-officedocument.wordprocessingml.document'
    request.app.state.store.log('export', f'导出 {format} 报告，活动 {campaign_id or "综合"}')
    return Response(content, media_type=media, headers={'Content-Disposition': f'attachment; filename="retail_report.{format}"'})

