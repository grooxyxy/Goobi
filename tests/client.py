import asyncio, json, os, sys
from pathlib import Path
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

async def main():
    script=Path('connect/bridge.py').resolve()
    assert script.is_file(), 'Konektor stdio tidak ada'
    async with stdio_client(StdioServerParameters(command=sys.executable,args=[str(script)],env={'RAUT_TOKEN':os.environ['RAUT_TOKEN']})) as streams:
        async with ClientSession(*streams) as session:
            init=await session.initialize()
            assert init.server_info.name=='raut-3d'
            tools=await session.list_tools()
            assert len(tools.tools)==7
            async def call(tool,**args):
                r=await session.call_tool(tool,args)
                assert not r.is_error,r.content
                return json.loads(r.content[0].text)
            before=await call('scene_info')
            obj=await call('create_object',shape='box',size=[2,2,2],name='Balok MCP')
            cutter=await call('create_object',shape='cylinder',size=[1,3,1])
            final=await call('boolean_mesh',id=obj['id'],other=cutter['id'],mode='subtract')
            assert 6<final['volume']<7
            assert len((await call('scene_info'))['items'])==len(before['items'])+1
            print('Python MCP SDK',init.protocol_version,len(tools.tools),'tools; boolean volume',final['volume'])
asyncio.run(main())
