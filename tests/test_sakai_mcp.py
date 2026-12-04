"""Synthetic Sakai HTTP responses; no live credentials, VM changes or model calls."""
import asyncio
import json
import time
from types import SimpleNamespace

import httpx
import jwt
import pytest
from cryptography.hazmat.primitives.asymmetric import rsa

from harness.mcp.sakai import IdentityMap, SakaiAPI, SakaiFailure, create_server
from harness.mcp.security import Principal, principal
from harness.mcp.entra import Verifier, AuthFailure

ROWS = [dict(tenant_id='tenant', object_id='oid-'+a, actor_id=a, role=r,
             sakai_user_id='sakai-'+a, sakai_eid=a.lower())
        for a,r in [('S1','Student'),('S2','Student'),('I1','Instructor'),('I2','Instructor')]]


@pytest.fixture
def pilot():
    identities = IdentityMap(ROWS)
    state = SimpleNamespace(calls=[], wrong_identity=False, wrong_member=False,
                            inactive=False, status=None, malformed=False, stale=False)
    def handler(request):
        path = request.url.path
        state.calls.append((request.method, path))
        if state.status and path != '/direct/session':
            return httpx.Response(state.status, text='PRIVATE remote error')
        if state.malformed and path != '/direct/session':
            return httpx.Response(200, text='<html>PRIVATE login page</html>')
        if path == '/direct/session':
            assert request.method == 'POST'
            from urllib.parse import parse_qs
            form = parse_qs(request.content.decode())
            assert form['_password'] == ['PRIVATE-test-password']
            return httpx.Response(201, headers={'Set-Cookie': 'pilot='+form['_username'][0]+'; Path=/; Secure'}, text='ok')
        assert request.method == 'GET'
        assert request.url.params['_validateSession'] == 'true'
        user = request.headers.get('cookie','').split('pilot=')[-1].upper()
        assert user in {'S1','S2','I1','I2'}
        if path == '/direct/session/current.json':
            return httpx.Response(200, json={'userId': 'wrong' if state.wrong_identity else 'sakai-'+user,
                                            'userEid': None if state.stale else user.lower()})
        site = 'course-a' if user in {'S1','I1'} else 'course-b'
        role = 'Instructor' if user.startswith('I') else 'Student'
        if path == '/direct/membership.json':
            return httpx.Response(200,json={'membership_collection':[
                {'userId': 'wrong' if state.wrong_member else 'sakai-'+user,
                 'locationReference':'/site/'+site, 'active':not state.inactive,'memberRole':role}]})
        if path == '/direct/site/'+site+'.json':
            return httpx.Response(200,json={'id':site,'title':'Test '+site,'type':'course','published':True,
                                            'contactEmail':'PRIVATE'})
        if path == '/direct/announcement/site/'+site+'.json':
            return httpx.Response(200,json={'announcement_collection':[
                {'siteId':site,'announcementId':'ann-'+site,'title':'Pilot '+site,
                 'body':'<p>Course news</p><script>PRIVATE script</script>', 'createdByDisplayName':'PRIVATE'}]})
        pytest.fail('Unexpected outbound URL: '+path)
    api = SakaiAPI('https://sakai.example', lambda identity: {'username':identity.sakai_eid,
                    'password':'PRIVATE-test-password'}, transport=httpx.MockTransport(handler))
    return identities, api, state


def who(actor='S1'):
    row=next(r for r in ROWS if r['actor_id']==actor)
    return Principal(actor,row['role'].lower(),tenant_id='tenant',object_id=row['object_id'],client_id='harness')


def invoke(pilot,name,args=None,person=None):
    identities,api,_=pilot
    saved=principal.set(person or who())
    try:
        server=create_server(api,identities)
        return asyncio.run(server._tool_manager.call_tool(name,args or {}))
    finally:
        principal.reset(saved)


@pytest.mark.parametrize('actor,site,role',[('S1','course-a','Student'),('S2','course-b','Student'),
                                        ('I1','course-a','Instructor'),('I2','course-b','Instructor')])
def test_only_current_user_sites(pilot,actor,site,role):
    value=invoke(pilot,'get_my_course_sites',person=who(actor))
    assert value['sites']==[{'site_id':site,'title':'Test '+site,'role':role}]
    assert 'PRIVATE' not in json.dumps(value)
    assert principal.get() is None


def test_announcement_projection_and_html(pilot):
    value=invoke(pilot,'get_site_announcements',{'site_id':'course-a'})
    assert value['announcements'][0]['body_text']=='Course news'
    assert value['content_is_untrusted'] is True
    assert 'PRIVATE' not in json.dumps(value)


@pytest.mark.parametrize('actor,target',[('S1','course-b'),('S2','course-a'),('I1','course-b'),('I2','course-a')])
def test_cross_course_denied_before_content_request(pilot,actor,target):
    result=invoke(pilot,'get_site_announcements',{'site_id':target},who(actor))
    assert result['error_type']=='AccessDenied'
    assert not any('/announcement/' in path for _,path in pilot[2].calls)


@pytest.mark.parametrize('flag,code',[('wrong_identity','SakaiIdentityMismatch'),
                                    ('wrong_member','SakaiIdentityMismatch'),('stale','SakaiIdentityMismatch')])
def test_wrong_or_expired_session_fails_closed(pilot,flag,code):
    setattr(pilot[2],flag,True)
    assert invoke(pilot,'get_my_course_sites')['error_type']==code


def test_inactive_membership_denied(pilot):
    pilot[2].inactive=True
    assert invoke(pilot,'get_my_course_sites')['sites']==[]
    assert invoke(pilot,'get_site_announcements',{'site_id':'course-a'})['error_type']=='AccessDenied'


@pytest.mark.parametrize('status,code',[(401,'SakaiAccessDenied'),(403,'SakaiAccessDenied'),
                                     (429,'SakaiUnavailable'),(503,'SakaiUnavailable'),(302,'SakaiProtocolError')])
def test_upstream_errors_sanitized(pilot,status,code):
    pilot[2].status=status
    result=invoke(pilot,'get_my_course_sites')
    assert result=={'error':code,'error_type':code}


def test_html_login_not_treated_as_empty_success(pilot):
    pilot[2].malformed=True
    assert invoke(pilot,'get_my_course_sites')['error_type']=='SakaiProtocolError'


@pytest.mark.parametrize('site', ['../course-b','https://evil.example','course-a?user=S2',''])
def test_arbitrary_urls_and_traversal_denied(pilot,site):
    result=invoke(pilot,'get_site_announcements',{'site_id':site})
    assert result['error_type']=='InvalidArguments'
    assert pilot[2].calls==[]


def test_services_and_unmapped_principals_denied(pilot):
    for person in [Principal('', 'service', True), Principal('S1','student'),
                   Principal('S2','student',tenant_id='tenant',object_id='oid-S1')]:
        assert invoke(pilot,'get_my_course_sites',person=person)['error_type']=='AccessDenied'
    assert pilot[2].calls==[]


def test_no_credential_fallback_or_leak(pilot):
    def missing(identity): raise RuntimeError('PRIVATE credential failure')
    pilot[1].credentials=missing
    assert invoke(pilot,'get_my_course_sites')['error_type']=='SakaiCredentialsUnavailable'
    assert pilot[2].calls==[]


def test_mapping_uniqueness_and_admin_exclusion():
    with pytest.raises(ValueError): IdentityMap(ROWS+[ROWS[0]])
    with pytest.raises(ValueError): IdentityMap([{**ROWS[0],'sakai_eid':'admin'}])


def test_read_only_tool_surface(pilot):
    tools=asyncio.run(create_server(pilot[1],pilot[0]).list_tools())
    assert {tool.name for tool in tools}=={'get_my_course_sites','get_site_announcements'}
    for tool in tools:
        assert not {'user_id','username','password','actor','role'} & set(tool.inputSchema.get('properties',{}))


def test_separate_sakai_audience_and_no_service_access():
    private=rsa.generate_private_key(public_exponent=65537,key_size=2048)
    keys=SimpleNamespace(get_signing_key_from_jwt=lambda token:SimpleNamespace(key=private.public_key()))
    verifier=Verifier('tenant','sakai-api',ROWS,clients={'harness'},services={},keys=keys)
    claims=dict(iss='https://login.microsoftonline.com/tenant/v2.0',tid='tenant',oid='oid-S1',azp='harness',
                aud='sakai-api',ver='2.0',iat=int(time.time()),exp=int(time.time())+300,
                scp='mcp.access',roles=['Student'])
    def token(c): return jwt.encode(c,private,algorithm='RS256')
    assert verifier.verify(token(claims)).actor=='S1'
    for changes in [dict(aud='fe'),dict(aud='zambeel'),dict(scp='other'),dict(roles=['Instructor']),
                    dict(azp='other'),dict(oid='unknown'),dict(exp=1)]:
        with pytest.raises(AuthFailure): verifier.verify(token({**claims,**changes}))
    app={k:v for k,v in claims.items() if k!='scp'}
    app.update(roles=['Academic.Read'],azp='fe-service')
    with pytest.raises(AuthFailure): verifier.verify(token(app))


def test_bounded_pagination_fails_closed(pilot):
    api=pilot[1]
    original=api.get
    def many(client,path,**params):
        if path=='/direct/membership.json':
            return {'membership_collection':[{'userId':'sakai-S1','locationReference':'/site/course-a',
                     'active':True,'memberRole':'Student'}]*100}
        return original(client,path,**params)
    api.get=many
    assert invoke(pilot,'get_my_course_sites')['error_type']=='SakaiResultLimit'


def test_cross_site_upstream_payload_rejected(pilot):
    api=pilot[1]
    original=api.get
    def wrong_site(client,path,**params):
        if '/announcement/' in path:
            return {'announcement_collection':[{'siteId':'course-b','body':'PRIVATE'}]}
        return original(client,path,**params)
    api.get=wrong_site
    assert invoke(pilot,'get_site_announcements',{'site_id':'course-a'})['error_type']=='SakaiProtocolError'


@pytest.mark.parametrize('url',['http://sakai.example','https://user:pass@sakai.example',
                              'https://sakai.example/path','https://sakai.example?url=evil'])
def test_https_origin_only(url):
    with pytest.raises(ValueError): SakaiAPI(url,lambda identity:{})


def test_real_http_mcp_with_signed_token(pilot):
    import socket
    import threading
    import uvicorn
    from mcp import ClientSession
    from mcp.client.streamable_http import streamable_http_client
    from harness.mcp.entra import BearerMiddleware
    private=rsa.generate_private_key(public_exponent=65537,key_size=2048)
    keys=SimpleNamespace(get_signing_key_from_jwt=lambda token:SimpleNamespace(key=private.public_key()))
    verifier=Verifier('tenant','sakai-api',ROWS,clients={'harness'},services={},keys=keys)
    claims=dict(iss='https://login.microsoftonline.com/tenant/v2.0',tid='tenant',oid='oid-S1',azp='harness',
                aud='sakai-api',ver='2.0',iat=int(time.time()),exp=int(time.time())+300,
                scp='mcp.access',roles=['Student'])
    bearer=jwt.encode(claims,private,algorithm='RS256')
    app=BearerMiddleware(create_server(pilot[1],pilot[0]).streamable_http_app(),verifier)
    sock=socket.socket(); sock.bind(('127.0.0.1',0)); port=sock.getsockname()[1]; sock.close()
    server=uvicorn.Server(uvicorn.Config(app,host='127.0.0.1',port=port,log_level='critical',access_log=False))
    thread=threading.Thread(target=server.run,daemon=True); thread.start()
    url=f'http://127.0.0.1:{port}/mcp'
    try:
        deadline=time.monotonic()+10
        while not server.started and time.monotonic()<deadline: time.sleep(.02)
        assert server.started
        for headers in [{},{'X-Demo-Actor':'S1','X-Demo-Role':'student'}]:
            assert httpx.post(url,headers=headers,json={},trust_env=False).status_code==401
        async def check():
            async with httpx.AsyncClient(headers={'Authorization':'Bearer '+bearer},trust_env=False) as http:
                async with streamable_http_client(url,http_client=http) as (read,write,_):
                    async with ClientSession(read,write) as session:
                        await session.initialize()
                        tools=await session.list_tools()
                        assert len(tools.tools)==2
                        result=await session.call_tool('get_my_course_sites',{})
                        assert not result.isError
                        def value(result):
                            return result.structuredContent or json.loads(''.join(
                                block.text for block in result.content if block.type=='text'))
                        assert value(result)['sites'][0]['site_id']=='course-a'
                        denied=await session.call_tool('get_site_announcements',{'site_id':'course-b'})
                        assert value(denied)['error_type']=='AccessDenied'
        asyncio.run(check())
    finally:
        server.should_exit=True; thread.join(timeout=10)
