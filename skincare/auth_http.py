"""Same-origin HTTP endpoints are required to set/delete HttpOnly cookies."""
import os
from starlette.responses import JSONResponse
from starlette.routing import Route
from starlette.concurrency import run_in_threadpool
from . import login_sessions as sessions


def response(data,status=200):
    return JSONResponse(data,status_code=status,headers={'Cache-Control':'no-store','Pragma':'no-cache'})


def same_origin(request):
    return (request.headers.get('origin')==f'{request.url.scheme}://{request.url.netloc}'
            and request.headers.get('sec-fetch-site','same-origin')=='same-origin'
            and request.headers.get('content-type','').split(';')[0]=='application/json')


def secure(request):
    return request.url.scheme=='https' or os.getenv('SESSION_COOKIE_SECURE')=='1'


async def issue(request):
    if not same_origin(request):return response({'ok':False},403)
    if len(await request.body())>256:return response({'ok':False},400)
    try:
        data=await request.json()
        token=await run_in_threadpool(sessions.redeem,data.get('ticket'))
        if not token:return response({'ok':False},401)
        await run_in_threadpool(sessions.revoke,request.cookies.get(sessions.COOKIE))
        result=response({'ok':True})
        result.set_cookie(sessions.COOKIE,token,max_age=sessions.LIFETIME,httponly=True,secure=secure(request),samesite='lax',path='/')
        return result
    except Exception:
        return response({'ok':False},503)


async def logout(request):
    if not same_origin(request):return response({'ok':False},403)
    try:
        data=await request.json()
        expected=data.get('expected_session')
        current=request.cookies.get(sessions.COOKIE)
        # An old tab must not delete a newer account's cookie after a switch.
        if expected and (not current or sessions.digest(current)!=expected):
            return response({'ok':True})
        await run_in_threadpool(sessions.revoke,request.cookies.get(sessions.COOKIE))
        result=response({'ok':True})
        result.delete_cookie(sessions.COOKIE,path='/',httponly=True,secure=secure(request),samesite='lax')
        return result
    except Exception:return response({'ok':False},503)


async def health(request):return response({'session_routes':1})

routes=[Route('/_skincare/session',issue,methods=['POST']),Route('/_skincare/logout',logout,methods=['POST']),Route('/_skincare/health',health,methods=['GET'])]
