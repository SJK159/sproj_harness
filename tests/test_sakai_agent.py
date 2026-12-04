"""BFF -> detached orchestrator -> real signed HTTP MCP -> synthetic Sakai HTTP.

No real passwords, Microsoft issuance or model calls. Live Sakai tested separately.
"""
import asyncio
import json
from types import SimpleNamespace

from cryptography.fernet import Fernet
from fastapi.testclient import TestClient
from langchain_core.messages import ToolMessage
import pytest

from api_helpers import events, scripted, session
from fakes import call
from test_bff import login_system, sign_in
from test_sakai_mcp import pilot, ROWS
from harness.api.app import create_app
from harness.context import HarnessContext
from harness.mcp.authenticated import current_transport
from harness.tools.sakai_tools import get_my_course_sites, get_site_announcements


def test_optional_sakai_bff_configuration(tmp_path,monkeypatch):
    from harness.api.bff import configured_bff
    mapping=tmp_path/'map.json'; mapping.write_text(json.dumps([
        {'tenant_id':'tenant','object_id':'oid','actor_id':'S1','role':'Student'}]))
    values=dict(HARNESS_AUTH_MODE='bff',HARNESS_ENTRA_TENANT_ID='tenant',HARNESS_CLIENT_ID='harness',
        HARNESS_CLIENT_SECRET='synthetic-secret',HARNESS_CALLBACK_URL='http://localhost:8000/auth/callback',
        HARNESS_FRONTEND_ORIGIN='http://localhost:5173',HARNESS_COOKIE_SECURE='false',
        HARNESS_AUTH_DB=str(tmp_path/'auth.db'),HARNESS_SESSION_KEY=Fernet.generate_key().decode(),
        HARNESS_IDENTITY_MAP=str(mapping),HARNESS_FE_SCOPE='api://fe/mcp.access',
        HARNESS_ZAMBEEL_SCOPE='api://zambeel/mcp.access')
    for key,value in values.items(): monkeypatch.setenv(key,value)
    monkeypatch.delenv('HARNESS_SAKAI_SCOPE',raising=False)
    assert set(configured_bff().settings.scopes)=={'fe','zambeel'}
    monkeypatch.setenv('HARNESS_SAKAI_SCOPE','api://sakai/mcp.access')
    assert configured_bff().settings.scopes['sakai']=='api://sakai/mcp.access'


def test_sakai_token_outage_does_not_block_fe_message(login_system, monkeypatch):
    """Sakai is acquired lazily; ordinary FE requests keep working if it is down."""
    from fastapi import HTTPException
    s = login_system
    monkeypatch.setenv('HARNESS_MCP_ALLOW_LOOPBACK', 'true')
    s.bff.settings.scopes['sakai'] = 'api://sakai/mcp.access'
    original = s.bff.application
    def application(cache):
        app, store = original(cache)
        acquire = app.acquire_token_silent
        def token(scopes, account):
            if scopes == ['api://sakai/mcp.access']:
                raise HTTPException(503, 'Sakai unavailable')
            return acquire(scopes, account)
        app.acquire_token_silent = token
        return app, store
    s.bff.application = application
    s.client = TestClient(create_app(s.flow.agent(scripted(call('get_my_profile'))), s.flow.store(), bff=s.bff))
    sign_in(s)
    sid = session(s.client)
    evs = events(s.client.post(f'/api/sessions/{sid}/messages', json={'student_id':'S1','text':'Show my profile'}))
    assert evs[-1]['status'] == 'answered'
    assert not any(c[0] == 'token' and c[1] == ['api://sakai/mcp.access'] for c in s.calls)


@pytest.mark.parametrize('authenticated',[False,True])
def test_no_demo_or_missing_transport_fallback(authenticated):
    saved=current_transport.set(None)
    try:
        runtime=SimpleNamespace(context=HarnessContext('S1',authenticated=authenticated))
        value=json.loads(get_my_course_sites.func(runtime=runtime))
        assert 'Verified student sign-in' in value['error']
    finally: current_transport.reset(saved)


def test_runtime_identity_must_match_transport():
    from harness.api.auth import Principal
    saved=current_transport.set(SimpleNamespace(person=Principal('tenant','other','S1','Student')))
    try:
        runtime=SimpleNamespace(context=HarnessContext('S1',tenant_id='tenant',object_id='s1',authenticated=True))
        assert 'error' in json.loads(get_my_course_sites.func(runtime=runtime))
    finally: current_transport.reset(saved)


def test_only_main_agent_has_sakai_tools(flow):
    from harness.introspect import agent_tool_map
    tools=agent_tool_map(flow.agent(scripted()))
    reads={'get_my_course_sites','get_site_announcements'}
    assert reads <= set(tools['main'])
    assert not reads & set(tools['eligibility-checker'])
    for tool in [get_my_course_sites,get_site_announcements]:
        assert not {'student_id','actor','password','token','runtime'} & set(tool.tool_call_schema.model_fields)
    from harness.agent import INTERRUPT_ON
    assert set(INTERRUPT_ON)=={'submit_case','execute_enrollment'}
    assert all(v['allowed_decisions']==['approve','reject'] for v in INTERRUPT_ON.values())


def test_bff_orchestrator_reads_and_denial_over_real_mcp(login_system,pilot,monkeypatch):
    import socket,threading,time
    import jwt,uvicorn
    from cryptography.hazmat.primitives.asymmetric import rsa
    from harness.mcp.entra import Verifier,BearerMiddleware
    from harness.mcp.sakai import IdentityMap,create_server
    s=login_system
    rows=[{**row,'object_id':row['actor_id'].lower()} for row in ROWS]
    private=rsa.generate_private_key(public_exponent=65537,key_size=2048)
    keys=SimpleNamespace(get_signing_key_from_jwt=lambda token:SimpleNamespace(key=private.public_key()))
    verifier=Verifier('tenant','sakai-api',rows,clients={'harness'},services={},keys=keys)
    app=BearerMiddleware(create_server(pilot[1],IdentityMap(rows)).streamable_http_app(),verifier)
    sock=socket.socket();sock.bind(('127.0.0.1',0));port=sock.getsockname()[1];sock.close()
    server=uvicorn.Server(uvicorn.Config(app,host='127.0.0.1',port=port,log_level='critical',access_log=False))
    thread=threading.Thread(target=server.run,daemon=True);thread.start()
    monkeypatch.setenv('HARNESS_SAKAI_MCP_URL',f'http://127.0.0.1:{port}/mcp')
    monkeypatch.setenv('HARNESS_MCP_ALLOW_LOOPBACK','true')
    s.bff.settings.scopes['sakai']='api://sakai-api/mcp.access'
    original=s.bff.application
    def application(cache):
        app,store=original(cache)
        acquire=app.acquire_token_silent
        def token(scopes,account):
            result=acquire(scopes,account)
            if scopes==['api://sakai-api/mcp.access']:
                result={'access_token':jwt.encode(dict(iss='https://login.microsoftonline.com/tenant/v2.0',
                    tid='tenant',oid='s1',azp='harness',aud='sakai-api',ver='2.0',
                    iat=int(time.time()),exp=int(time.time())+300,scp='mcp.access',roles=['Student']),
                    private,algorithm='RS256')}
            return result
        app.acquire_token_silent=token
        return app,store
    s.bff.application=application
    agent=s.flow.agent(scripted(call('get_my_course_sites'),
        call('get_site_announcements',site_id='course-a'),
        call('get_site_announcements',site_id='course-b')))
    s.client=TestClient(create_app(agent,s.flow.store(),bff=s.bff))
    try:
        deadline=time.monotonic()+10
        while not server.started and time.monotonic()<deadline: time.sleep(.02)
        assert server.started
        sign_in(s)
        before=s.flow.db.execute('SELECT COUNT(*) FROM enrollments').fetchone()[0]
        sid=session(s.client)
        evs=events(s.client.post(f'/api/sessions/{sid}/messages',json={'student_id':'S1','text':'Read my LMS announcements'}))
        assert evs[-1]['status']=='answered',evs[-1]
        messages=agent.get_state({'configurable':{'thread_id':sid}}).values['messages']
        results={m.name:[] for m in messages if isinstance(m,ToolMessage)}
        for message in messages:
            if isinstance(message,ToolMessage): results[message.name].append(json.loads(message.content))
        assert results['get_my_course_sites'][0]['sites'][0]['site_id']=='course-a'
        assert results['get_site_announcements'][0]['announcements'][0]['title']=='Pilot course-a'
        assert results['get_site_announcements'][1]['error_type']=='AccessDenied'
        assert s.flow.db.execute('SELECT COUNT(*) FROM cases').fetchone()[0]==0
        assert s.flow.db.execute('SELECT COUNT(*) FROM enrollments').fetchone()[0]==before
        saved=json.dumps([str(m.content) for m in messages])
        assert 'PRIVATE-test-password' not in saved and 'synthetic-refresh-cache' not in saved and 'eyJ' not in saved
        assert any(c[0]=='token' and c[1]==['api://sakai-api/mcp.access'] for c in s.calls)
    finally:
        server.should_exit=True;thread.join(timeout=10)


def test_sakai_denial_is_domain_result_and_other_failures_stay_operational(monkeypatch):
    from test_authenticated_mcp import setup_transport
    from harness.mcp.authenticated import MCPUnavailable
    for code in ['AccessDenied','SakaiAccessDenied','InvalidArguments','SakaiUnavailable','SakaiIdentityMismatch']:
        client,_=setup_transport(monkeypatch,result=SimpleNamespace(isError=False,
            structuredContent={'error_type':code,'error':'PRIVATE upstream detail'}))
        client.urls['sakai']='https://sakai.example/mcp'
        if code in {'AccessDenied','SakaiAccessDenied','InvalidArguments'}:
            value=asyncio.run(client.call('sakai','get_my_course_sites',{},actor='S1'))
            assert value=={'error':code,'error_type':code}
        else:
            with pytest.raises(MCPUnavailable): asyncio.run(client.call('sakai','get_my_course_sites',{},actor='S1'))
