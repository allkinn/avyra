import requests


def ready(client):
    project = client.post('/api/v1/projects', json={}).json()
    pid = project['id']
    for text in ['sensor suhu', 'elektronika', 'eksperimen', 'laboratorium', '500 ribu', 'empat bulan', 'tidak ada']:
        assert client.post(f'/api/v1/projects/{pid}/discovery/messages', json={'content': text}).status_code == 200
    root = f'/api/v1/projects/{pid}'
    assert client.post(root+'/submit-to-supervisor', json={'topic_brief':'Pengukuran suhu dan kelembapan menggunakan sensor digital di laboratorium.'}).status_code == 200
    assert client.post(root+'/supervisor-reviews', json={'feedback_text':'Setuju, periksa kalibrasi sensor.', 'decision':'approved'}).status_code == 201
    assert client.post(root+'/start-proposal').status_code == 200
    return root


def test_topic_checks_and_approval_gate(client):
    pid=client.post('/api/v1/projects',json={}).json()['id']
    root=f'/api/v1/projects/{pid}'
    assert client.get(root+'/proposal').status_code == 200
    for text in ['sensor suhu','elektronika','eksperimen','laboratorium','500 ribu','empat bulan','tidak ada']:
        client.post(root+'/discovery/messages',json={'content':text})
    assert client.get(root+'/proposal').status_code == 200
    for topic in ['wleee wleee wleee sensor suhu ini', 'haha haha haha haha']:
        assert client.post(root+'/submit-to-supervisor',json={'topic_brief':topic}).status_code == 422
    assert client.post(root+'/submit-to-supervisor',json={'topic_brief':'Pengukuran suhu menggunakan sensor digital untuk pengamatan lingkungan.'}).status_code == 200
    assert client.patch(root, json={'topic_brief':'Topik lain tanpa membuka kembali.'}).status_code == 409
    assert client.post(root+'/supervisor-reviews',json={'feedback_text':'wleee','decision':'approved'}).status_code == 422
    assert client.get(root).json()['current_stage']=='awaiting_supervisor'


def test_sources_drafts_and_model_failures(client, monkeypatch):
    from backend.app.api.v1.routes import proposal
    root=ready(client)
    url=root+'/proposal'
    data=client.get(url).json()
    assert data['version']==0
    assert client.post(url+'/generate',json={'version':0}).status_code==422
    papers=[{'doi':'10.1234/example','title':'Research','authors':'A B','year':2024,'venue':'Journal'}, {'doi':'garbage','title':'bad'}]
    monkeypatch.setattr(proposal,'search_crossref',lambda *args: papers)
    response=client.post(url+'/search',json={'query':'temperature sensors','version':0})
    assert response.status_code==200
    data=response.json()
    assert len(data['sources'])==1
    assert client.put(url+'/sources',json={'version':1,'dois':['10.9999/fake']}).status_code==422
    data=client.put(url+'/sources',json={'version':1,'dois':['10.1234/example']}).json()
    assert data['version']==2
    sections={'bab1':'Teks awal','bab2':'','bab3':''}
    data=client.put(url,json={'version':2,'sections':sections}).json()
    assert data['sections']==sections
    assert client.put(url,json={'version':2,'sections':sections}).status_code==409
    monkeypatch.setattr(proposal,'search_crossref',lambda *args: (_ for _ in ()).throw(requests.ConnectionError()))
    assert client.post(url+'/search',json={'query':'sensor','version':3}).status_code==502
    assert client.get(url).json()['sections']==sections
    monkeypatch.setattr(proposal,'generate_text',lambda *args: {'content':'not valid json'})
    assert client.post(url+'/generate',json={'version':3}).status_code==502
    assert client.get(url).json()['sections']==sections
    monkeypatch.setattr(proposal,'generate_text',lambda *args: {'content':'{"bab1":"[S9]", "bab2":"draft", "bab3":"draft"}'})
    assert client.post(url+'/generate',json={'version':3}).status_code==502
    monkeypatch.setattr(proposal,'generate_text',lambda *args: {'content':'{"bab1":"Masalah [S1]", "bab2":"[PERLU VERIFIKASI]", "bab3":"Rancangan awal"}'})
    data=client.post(url+'/generate',json={'version':3}).json()
    assert data['sections']['bab1']=='Masalah [S1]'
    monkeypatch.setattr(proposal,'generate_text',lambda *args: {'content':'Perlu verifikasi kalibrasi.'})
    data=client.post(url+'/review',json={'version':4}).json()
    assert 'kalibrasi' in data['review']
    assert client.delete(root).status_code == 204
    assert client.get(url).status_code == 404


def test_cloud_consent_and_export(client, monkeypatch):
    from backend.app.ai.domain import GenerationResult
    from backend.app.api.v1.routes import ai, proposal
    import io
    from docx import Document

    root=ready(client)
    url=root+'/proposal'
    client.get(url)
    monkeypatch.setattr(proposal,'search_crossref',lambda *args: [{'doi':'10.1234/a','title':'Paper','authors':'Researcher','year':2024,'venue':'Journal'}])
    client.post(url+'/search',json={'query':'sensor','version':0}).raise_for_status()
    client.put(url+'/sources',json={'dois':['10.1234/a'],'version':1}).raise_for_status()
    monkeypatch.setenv('AVYRA_OPENAI_API_KEY','dummy')
    connection=client.post('/api/v1/ai/connections',json={'provider':'openai','connection_type':'managed'}).json()
    monkeypatch.setattr(ai,'resolve_target',lambda db,**kw:(db.get(ai.AIProviderConnection,connection['id']),'mock'))
    monkeypatch.setattr(ai,'gateway_generate',lambda *args,**kw: GenerationResult('{"bab1":"Latar [S1]", "bab2":"Teori", "bab3":"Metode"}','openai','mock'))
    assert client.post(url+'/generate',json={'version':2}).status_code==403
    client.patch('/api/v1/ai/preferences',json={'cloud_allowed':True}).raise_for_status()
    assert client.post(url+'/generate',json={'version':2}).status_code==428
    assert client.get(url).json()['sections']['bab1']==''
    assert client.post(url+'/generate',json={'version':2,'confirm_cloud_data_transfer':True}).status_code==200
    result=client.get(url+'/export.docx')
    assert result.status_code==200
    text='\n'.join(p.text for p in Document(io.BytesIO(result.content)).paragraphs)
    assert 'Latar (' in text and '10.1234/a' in text


def test_source_markers_remain_stable_across_searches(client, monkeypatch):
    from backend.app.api.v1.routes import proposal
    root=ready(client)
    url=root+'/proposal'
    client.get(url)
    results=iter([[{'doi':'10.1234/a','title':'A'}],[{'doi':'10.1234/b','title':'B'}]])
    monkeypatch.setattr(proposal,'search_crossref',lambda *args:next(results))
    client.post(url+'/search',json={'query':'sensor','version':0}).raise_for_status()
    data=client.post(url+'/search',json={'query':'laser','version':1}).json()
    assert [(s['doi'],s['number']) for s in data['sources']]==[('10.1234/a',1),('10.1234/b',2)]


def test_reopen_topic_preserves_old_proposal_and_keeps_it_accessible(client):
    root = ready(client)
    url = root + '/proposal'
    client.get(url).raise_for_status()
    sections = {'bab1': 'Draf lama', 'bab2': '', 'bab3': ''}
    client.put(url, json={'version': 0, 'sections': sections}).raise_for_status()
    client.post(root + '/reopen-topic').raise_for_status()
    assert client.get(root).json()['current_stage'] == 'topic_exploration'
    assert client.get(url).json()["sections"] == sections
    assert client.post(root + '/start-proposal').status_code == 409
    client.post(root + '/submit-to-supervisor', json={'topic_brief': 'Evaluasi sensor suhu digital menggunakan alat ukur pembanding terkalibrasi.'}).raise_for_status()
    client.post(root + '/supervisor-reviews', json={'feedback_text': 'Usulan revisi sudah disetujui.', 'decision': 'approved'}).raise_for_status()
    client.post(root + '/start-proposal').raise_for_status()
    assert client.get(url).json()['sections'] == sections
    assert len(client.get(root + '/supervisor-reviews').json()) == 2


def test_revision_preview_apply_and_history(client, monkeypatch):
    import json
    from backend.app.api.v1.routes import proposal
    root = ready(client)
    url = root + "/proposal"
    original = {"bab1": "Pendahuluan lama", "bab2": "Teori lama", "bab3": "Metode lama"}
    revised = {**original, "bab3": "Metode pengujian direvisi"}
    client.put(url, json={"version": 0, "sections": original}).raise_for_status()
    monkeypatch.setattr(proposal, "generate_text", lambda *args: {"content": json.dumps({"analysis": "Perbaiki pengujian Bab III", "questions": "", "sections": revised})})
    result = client.post(url + "/revision", json={"version": 1, "feedback": "Perinci pengujian"}).json()
    assert result["sections"] == original
    assert result["revision_preview"]["sections"] == revised
    assert client.post(url + "/revision/apply", json={"version": 1, "chapters": ["bab3"]}).status_code == 409
    result = client.post(url + "/revision/apply", json={"version": 2, "chapters": ["bab3"]}).json()
    assert result["sections"] == revised
    assert result["revision_history"][0]["before"] == original
    result = client.put(url, json={"version": 3, "sections": original}).json()
    assert result["revision_history"][0]["after"] == revised
    assert client.get(url).json()["proposal_status"] == "revision"


def test_feedback_document_extraction_and_limits(client):
    import io
    from docx import Document
    root = ready(client)
    url = root + '/proposal/revision/document?filename='
    response = client.post(url + 'catatan.txt', content='Perbaiki metode pengujian.'.encode())
    assert response.status_code == 200
    assert response.json()['text'] == 'Perbaiki metode pengujian.'
    doc = Document()
    doc.add_paragraph('Tambahkan validasi sensor.')
    data = io.BytesIO()
    doc.save(data)
    assert client.post(url + 'catatan.docx', content=data.getvalue()).json()['text'] == 'Tambahkan validasi sensor.'
    assert client.post(url + 'catatan.txt', content=b'x' * 8001).json()['text'] == 'x' * 8001
    assert client.post(url + 'catatan.txt', content=b'x' * (5 * 1024 * 1024 + 1)).status_code == 413
    assert client.post(url + 'catatan.pdf', content=b'bad').status_code == 422
    assert client.post(url + 'catatan.exe', content=b'text').status_code == 422


def test_long_feedback_keeps_original_while_bounding_model_context(client, monkeypatch):
    import json
    from backend.app.api.v1.routes import proposal
    url = ready(client) + "/proposal"
    draft = {"bab1": "Pendahuluan", "bab2": "Teori", "bab3": "Metode"}
    client.put(url, json={"version": 0, "sections": draft}).raise_for_status()
    body = "Uraian rinci. " * 3300
    feedback = body + " Perjelas validasi sensor terhadap alat acuan. " + body.rstrip()

    def reviewer(req, db):
        prompt = req.messages[0].content
        assert len(prompt) <= 40000
        assert "validasi sensor" in json.loads(prompt)["masukan"]
        assert "Cuplikan" in prompt
        return {"content": json.dumps({"analysis": "Usulan perubahan", "sections": draft})}

    monkeypatch.setattr(proposal, "generate_text", reviewer)
    result = client.post(url + "/revision", json={"version": 1, "feedback": feedback})
    assert result.json()["revision_preview"]["feedback"] == feedback
