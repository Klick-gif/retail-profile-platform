import csv
import io

from fastapi import APIRouter, Request
from fastapi.responses import Response

from routers.schemas import CampaignRequest, EventsRequest, SimulateRequest, TemplateRequest

router = APIRouter(prefix='/api/marketing', tags=['营销策略'])


@router.get('/templates')
def templates(request: Request):
    return request.app.state.marketing.templates()


@router.post('/templates')
def create_template(values: TemplateRequest, request: Request):
    return request.app.state.marketing.save_template(values.model_dump())


@router.put('/templates/{tid}')
def edit_template(tid: str, values: TemplateRequest, request: Request):
    return request.app.state.marketing.save_template(values.model_dump(), tid)


@router.get('/matches')
def matches(request: Request, segment_id: str | None = None):
    return request.app.state.marketing.matches(segment_id)


@router.get('/campaigns')
def campaigns(request: Request):
    return request.app.state.marketing.campaigns()


@router.post('/campaigns')
def create_campaign(values: CampaignRequest, request: Request):
    return request.app.state.marketing.create_campaign(values.model_dump())


@router.get('/campaigns/{cid}')
def detail(cid: str, request: Request):
    return request.app.state.marketing.campaign(cid)


@router.get('/campaigns/{cid}/outbox')
def outbox(cid: str, request: Request, format: str = 'json'):
    request.app.state.marketing.campaign(cid)
    rows = request.app.state.store.read(f'reports/outbox_{cid}.json', [])
    if format == 'json':
        return rows
    if format != 'csv':
        raise ValueError('支持 json/csv 格式')
    stream = io.StringIO()
    writer = csv.DictWriter(stream, fieldnames=list(rows[0]) if rows else ['one_id'])
    writer.writeheader()
    writer.writerows(rows)
    return Response(stream.getvalue().encode('utf-8-sig'), media_type='text/csv', headers={'Content-Disposition': f'attachment; filename="outbox_{cid}.csv"'})


@router.post('/campaigns/{cid}/events')
def events(cid: str, values: EventsRequest, request: Request):
    return request.app.state.marketing.add_events(cid, [e.model_dump(mode='json') for e in values.events])


@router.post('/campaigns/{cid}/simulate')
def simulate(cid: str, values: SimulateRequest, request: Request):
    return request.app.state.marketing.simulate(cid, values.seed)

