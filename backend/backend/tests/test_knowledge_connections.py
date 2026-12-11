import asyncio
import logging
import httpx
from app.config import Settings
from app.services import ima_kb


def test_search_keys_read_dotenv(tmp_path, monkeypatch):
    monkeypatch.delenv('TAVILY_API_KEYS', raising=False)
    env = tmp_path / '.env'
    env.write_text('TAVILY_API_KEYS=test-one,test-two\n', encoding='utf-8')
    settings = Settings(_env_file=env)
    assert settings.tavily_api_keys.split(',') == ['test-one','test-two']


def test_ima_headers_trim():
    headers = ima_kb._headers(' client\t', ' test-secret\t')
    assert headers['ima-openapi-clientid'] == 'client'
    assert headers['ima-openapi-apikey'] == 'test-secret'


def test_ima_error_logs_do_not_leak_header(monkeypatch, caplog):
    async def fail(*args, **kwargs):
        raise httpx.LocalProtocolError('Illegal header: test-private-secret')
    monkeypatch.setattr(httpx.AsyncClient, 'post', fail)
    with caplog.at_level(logging.ERROR):
        assert asyncio.run(ima_kb._post('/test', {})) is None
    assert 'test-private-secret' not in caplog.text
    assert 'LocalProtocolError' in caplog.text


def test_ima_list_preserves_current_api_fields(monkeypatch):
    from app.routers import knowledge
    async def config(db):
        return {'client_id':'test-client','api_key':'test-key'}
    async def bases(*args, **kwargs):
        return [{'kb_id':'test-id','kb_name':'党建知识库'}]
    monkeypatch.setattr(knowledge, 'get_ima_config', config)
    monkeypatch.setattr(knowledge.ima_kb, 'search_knowledge_bases', bases)
    result = asyncio.run(knowledge.list_ima_knowledge_bases(query='', _user=None, db=None))
    assert result['bases'][0]['kb_id'] == 'test-id'
    assert result['bases'][0]['kb_name'] == '党建知识库'
    assert '_raw_sample' not in result
