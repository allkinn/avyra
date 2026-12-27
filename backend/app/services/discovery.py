from __future__ import annotations
from backend.app.services.discovery_guidance import clarify, offline, model_guidance, normalize
from sqlalchemy import select, update
from sqlalchemy.orm import Session
from backend.app.models.conversation import ProjectMessage
from backend.app.models.project import ResearchProject, utc_now
from backend.app.models.discussion import Discussion
from backend.app.models.proposal import ProposalWorkspace

DISCOVERY_QUESTIONS = [
    (
        "interests",
        "Kita mulai dari hal yang paling dekat dengan lu. Topik, fenomena, alat, atau kegiatan apa di Fisika yang paling bikin lu penasaran? Belum punya ide spesifik juga nggak masalah.",
    ),
    (
        "skills",
        "Sekarang soal bekal yang lu punya. Mata kuliah, praktikum, software, pemrograman, elektronika, pengolahan data, atau keterampilan apa yang paling lu kuasai atau ingin pelajari?",
    ),
    (
        "method_preference",
        "Lu lebih nyaman atau tertarik dengan penelitian seperti apa: eksperimen dan merakit alat, pengukuran sensor, pemrograman/pengolahan sinyal, simulasi dan pemodelan, atau kombinasi?",
    ),
    (
        "facilities",
        "Kita cek sumber daya nyata. Laboratorium, alat ukur, sensor, komponen elektronik, komputer, dataset, tempat penelitian, atau calon narasumber apa yang mungkin bisa lu akses? Sebutkan juga yang belum pasti.",
    ),
    (
        "budget",
        "Kira-kira berapa anggaran pribadi yang realistis untuk TA? Boleh kisaran, misalnya di bawah Rp500 ribu, Rp500 ribu–Rp1,5 juta, Rp1,5–3 juta, lebih dari itu, atau belum tahu. Jangan masukkan data finansial yang sensitif.",
    ),
    (
        "timeline",
        "Bagaimana target waktu lu? Kapan ingin mulai, kapan target seminar proposal, dan berapa jam per minggu yang realistis buat penelitian?",
    ),
    (
        "constraints",
        "Terakhir, ada batasan atau preferensi lain? Misalnya tidak ingin melibatkan responden manusia, akses lab terbatas, harus selesai dalam semester tertentu, ingin topik yang bisa dibuat prototipe, atau ada arahan awal dari dosen.",
    ),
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
    return list(
        db.scalars(
            select(ProjectMessage)
            .where(ProjectMessage.project_id == project_id)
            .order_by(ProjectMessage.created_at.asc(), ProjectMessage.id.asc())
        ).all()
    )


def _seed(db: Session, project: ResearchProject) -> list[ProjectMessage]:
    items = _messages(db, project.id)
    if not items:
        db.add(
            ProjectMessage(
                project_id=project.id,
                role="assistant",
                content=DISCOVERY_QUESTIONS[0][1],
                discovery_field=DISCOVERY_QUESTIONS[0][0],
            )
        )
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
        "next_question": None
        if completed
        else (last_assistant.content if last_assistant else None),
        "messages": [
            {
                "id": m.id,
                "role": m.role,
                "content": m.content,
                "discovery_field": m.discovery_field,
                "created_at": m.created_at,
            }
            for m in messages
        ],
        "student_context": project.student_context or {},
    }


def suggestions(db: Session, project_id: str) -> list[dict[str, str]]:
    """Offer traceable research context; never infer personal resources or skills."""
    project = _project(db, project_id)
    if (project.student_context or {}).get("interests") or project.current_stage != "discovery":
        return []
    discussion = db.get(Discussion, project_id)
    if discussion and discussion.profile == project.student_context and discussion.approvals:
        approved = discussion.approvals[-1]
        summary = str(approved.get("summary") or "").strip()
        if approved.get("version") == discussion.version and summary:
            return [{"field": "interests", "source": "discussion", "value": summary[:1000]}]
    workspace = db.get(ProposalWorkspace, project_id)
    if workspace:
        selected = set(workspace.selected_dois or [])
        titles = [str(s.get("title") or "").strip() for s in (workspace.sources or [])
                  if s.get("doi") in selected and str(s.get("title") or "").strip()][:3]
        if titles:
            return [{"field": "interests", "source": "literature", "value": ("Literatur yang ingin diteliti: " + "; ".join(titles))[:1000]}]
    return []


def apply_suggestion(db: Session, project_id: str, source: str, value: str, field: str = "interests") -> dict:
    project = _project(db, project_id)
    messages = _seed(db, project)
    db.refresh(project)
    previous_updated_at = project.updated_at
    context = dict(project.student_context or {})
    previous_context = dict(context)
    discussion = db.get(Discussion, project_id) if source in {"discussion", "discussion_quote"} else None
    discussion_version = discussion.version if discussion and discussion.profile == previous_context else None
    allowed = set(dict(DISCOVERY_QUESTIONS))
    if field not in allowed or context.get(field) or project.current_stage != "discovery":
        raise ValueError("Jawaban ini sudah terisi atau Discovery telah selesai.")
    if source == "discussion_quote":
        valid = bool(discussion and len(value.strip()) >= 3 and any(
            value in str(turn.get("text") or "") for turn in discussion.turns or []
        ))
    else:
        valid = field == "interests" and any(s["source"] == source and s["value"] == value for s in suggestions(db, project_id))
    if not valid:
        raise ValueError("Usulan berubah atau jawaban sudah terisi. Muat ulang sebelum menyimpan.")
    context[field] = value
    stage = project.current_stage
    if messages[-1].discovery_field == field:
        next_field, question = next(((k, q) for k, q in DISCOVERY_QUESTIONS if k not in context), ("complete", ""))
        if next_field == "complete":
            stage = "topic_exploration"
            question = COMPLETE_MESSAGE
        db.add(ProjectMessage(project_id=project.id, role="assistant", content=question, discovery_field=next_field))
    result = db.execute(update(ResearchProject).where(
        ResearchProject.id == project.id, ResearchProject.current_stage == "discovery",
        ResearchProject.updated_at == previous_updated_at,
    ).values(student_context=context, current_stage=stage, updated_at=utc_now()))
    if result.rowcount != 1:
        db.rollback()
        raise ValueError("Profil berubah di tab lain. Muat ulang sebelum menyimpan usulan.")
    if discussion_version is not None:
        changed = db.execute(update(Discussion).where(
            Discussion.project_id == project.id, Discussion.version == discussion_version,
        ).values(profile=context))
        if changed.rowcount != 1:
            db.rollback()
            raise ValueError("Diskusi berubah di tab lain. Muat ulang sebelum menyimpan usulan.")
    db.commit()
    return get_state(db, project_id)


def revisit(db: Session, project_id: str, field: str) -> dict:
    project = _project(db, project_id)
    context = dict(project.student_context or {})
    questions = dict(DISCOVERY_QUESTIONS)
    if (
        project.current_stage not in {"discovery", "topic_exploration"}
        or field not in questions
        or field not in context
    ):
        raise ValueError("Jawaban ini tidak bisa dibuka kembali.")
    del context[field]
    project.student_context = context
    project.current_stage = "discovery"
    db.add(
        ProjectMessage(
            project_id=project.id,
            role="assistant",
            content="Oke, kita bahas ulang. " + questions[field],
            discovery_field=field,
        )
    )
    db.commit()
    return get_state(db, project_id)


def add_message(
    db: Session, project_id: str, content: str, *, generate=None, expected_field=None
) -> dict:
    project = _project(db, project_id)
    messages = _seed(db, project)
    field = messages[-1].discovery_field
    if project.current_stage != "discovery" or field not in dict(DISCOVERY_QUESTIONS):
        raise ValueError("Discovery sudah selesai. Lanjutkan ke tahap eksplorasi topik.")
    if expected_field and expected_field != field:
        raise ValueError("Pertanyaan berubah. Muat ulang riset dulu.")
    clean = content.strip()
    if not clean:
        raise ValueError("Pesan tidak boleh kosong.")
    context = dict(project.student_context or {})
    explicit = clean.lower().startswith("catat:")
    answer = clean[6:].strip() if explicit else clean
    repeated = any(normalize(str(v)) == normalize(answer) for v in context.values())
    follow_up = clarify(field, answer, repeated and not explicit)
    next_field, question = next(
        ((k, q) for k, q in DISCOVERY_QUESTIONS if k != field and k not in context),
        ("complete", ""),
    )
    if not follow_up and not explicit:
        if generate:
            result = model_guidance(generate, field, context, messages, clean, question)
            if not result.reply.strip():
                raise ValueError(
                    "Model tidak mengembalikan jawaban. Coba lagi atau pakai panduan lokal."
                )
            if result.accepted:
                question = result.reply
            else:
                follow_up = result.reply
        else:
            follow_up = offline(field, clean)
            if not follow_up and field == "interests":
                question = f"Lu menyebut “{clean[:100]}”. Pernah coba sesuatu yang berkaitan dengan itu, atau ada keterampilan yang ingin lu pelajari dari nol?"
    if follow_up:
        next_field, question = field, follow_up
    else:
        context[field] = answer
        project.student_context = context
        if next_field == "complete":
            project.current_stage = "topic_exploration"
            question = (question + "\n\n" + COMPLETE_MESSAGE).strip()
    db.add(ProjectMessage(project_id=project.id, role="user", content=clean, discovery_field=field))
    db.add(
        ProjectMessage(
            project_id=project.id, role="assistant", content=question, discovery_field=next_field
        )
    )
    db.commit()
    return get_state(db, project_id)
