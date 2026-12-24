from __future__ import annotations
from sqlalchemy import select
from sqlalchemy.orm import Session
from backend.app.models.conversation import ProjectMessage
from backend.app.models.project import ResearchProject

DISCOVERY_QUESTIONS = [
    ("interests", "Kita mulai dari hal yang paling dekat dengan lu. Topik, fenomena, alat, atau kegiatan apa di Fisika yang paling bikin lu penasaran? Belum punya ide spesifik juga nggak masalah."),
    ("skills", "Sekarang soal bekal yang lu punya. Mata kuliah, praktikum, software, pemrograman, elektronika, pengolahan data, atau keterampilan apa yang paling lu kuasai atau ingin pelajari?"),
    ("method_preference", "Lu lebih nyaman atau tertarik dengan penelitian seperti apa: eksperimen dan merakit alat, pengukuran sensor, pemrograman/pengolahan sinyal, simulasi dan pemodelan, atau kombinasi?"),
    ("facilities", "Kita cek sumber daya nyata. Laboratorium, alat ukur, sensor, komponen elektronik, komputer, dataset, tempat penelitian, atau calon narasumber apa yang mungkin bisa lu akses? Sebutkan juga yang belum pasti."),
    ("budget", "Kira-kira berapa anggaran pribadi yang realistis untuk TA? Boleh kisaran, misalnya di bawah Rp500 ribu, Rp500 ribu–Rp1,5 juta, Rp1,5–3 juta, lebih dari itu, atau belum tahu. Jangan masukkan data finansial yang sensitif."),
    ("timeline", "Bagaimana target waktu lu? Kapan ingin mulai, kapan target seminar proposal, dan berapa jam per minggu yang realistis buat penelitian?"),
    ("constraints", "Terakhir, ada batasan atau preferensi lain? Misalnya tidak ingin melibatkan responden manusia, akses lab terbatas, harus selesai dalam semester tertentu, ingin topik yang bisa dibuat prototipe, atau ada arahan awal dari dosen."),
]
COMPLETE_MESSAGE = (
    "Makasih, gambaran awal tentang minat, kemampuan, preferensi, fasilitas, anggaran, "
    "waktu, dan batasan lu sudah tersimpan. Tahap berikutnya adalah mengolah profil ini "
    "menjadi beberapa alternatif topik yang realistis, lalu membandingkan bukti literaturnya. "
    "Belum ada topik yang diputuskan otomatis; lu tetap memilih dan membawanya ke pembimbing."
)

def _project(db: Session, project_id: str) -> ResearchProject:
    item = db.get(ResearchProject, project_id)
    if item is None:
        raise LookupError("Project tidak ditemukan.")
    return item

def _messages(db: Session, project_id: str) -> list[ProjectMessage]:
    return list(db.scalars(
        select(ProjectMessage).where(ProjectMessage.project_id == project_id)
        .order_by(ProjectMessage.created_at.asc(), ProjectMessage.id.asc())
    ).all())

def _seed(db: Session, project: ResearchProject) -> list[ProjectMessage]:
    items = _messages(db, project.id)
    if not items:
        db.add(ProjectMessage(project_id=project.id, role="assistant", content=DISCOVERY_QUESTIONS[0][1], discovery_field=DISCOVERY_QUESTIONS[0][0]))
        db.commit()
        items = _messages(db, project.id)
    return items

def get_state(db: Session, project_id: str) -> dict:
    project = _project(db, project_id)
    messages = _seed(db, project)
    last_assistant = next((m for m in reversed(messages) if m.role == "assistant"), None)
    field = last_assistant.discovery_field if last_assistant else None
    completed = field == "complete" or project.current_stage != "discovery"
    return {
        "project_id": project.id,
        "completed": completed,
        "current_field": None if completed else field,
        "next_question": None if completed else (last_assistant.content if last_assistant else None),
        "messages": [{"id":m.id,"role":m.role,"content":m.content,"discovery_field":m.discovery_field,"created_at":m.created_at} for m in messages],
        "student_context": project.student_context or {},
    }

def add_message(db: Session, project_id: str, content: str) -> dict:
    project = _project(db, project_id)
    messages = _seed(db, project)
    last_assistant = next((m for m in reversed(messages) if m.role == "assistant"), None)
    field = last_assistant.discovery_field if last_assistant else None
    if project.current_stage != "discovery" or field == "complete":
        raise ValueError("Discovery sudah selesai. Lanjutkan ke tahap eksplorasi topik.")
    index = next((i for i, item in enumerate(DISCOVERY_QUESTIONS) if item[0] == field), None)
    if index is None:
        raise RuntimeError("Tahap percakapan discovery tidak valid.")
    clean = content.strip()
    if not clean:
        raise ValueError("Pesan tidak boleh kosong.")
    db.add(ProjectMessage(project_id=project.id, role="user", content=clean, discovery_field=field))
    context = dict(project.student_context or {})
    context[field] = clean
    project.student_context = context
    next_index = index + 1
    if next_index < len(DISCOVERY_QUESTIONS):
        next_field, question = DISCOVERY_QUESTIONS[next_index]
        db.add(ProjectMessage(project_id=project.id, role="assistant", content=question, discovery_field=next_field))
    else:
        db.add(ProjectMessage(project_id=project.id, role="assistant", content=COMPLETE_MESSAGE, discovery_field="complete"))
        project.current_stage = "topic_exploration"
    db.commit()
    return get_state(db, project_id)
