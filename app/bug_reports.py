"""Privacy-conscious, offline-first user bug reports.

Reports are created locally with a stable receipt ID. Remote GitHub submission
is opt-in and uses an existing authenticated GitHub CLI account; no app tokens.
No SQLite, game packets, filesystem paths, or profile UUIDs are attached.
"""
import datetime
import base64
import hashlib
import json
import os
import pathlib
import re
import shutil
import subprocess
import tempfile
import uuid

REPO = 'OldDubcev/AI-Race-Engineer'
MAX_REPORTS = 500
MAX_IMAGES = 3
MAX_IMAGE_BYTES = 850 * 1024
ATTACHMENT_BRANCH = 'feedback-attachments'
MAX_TITLE = 140
MAX_DETAILS = 4000
MAX_STEPS = 3000
STATUS = {'pending', 'submitted'}


class ReportError(ValueError):
    pass


def data_folder(base=None):
    if base is not None:
        return pathlib.Path(base)
    # The 0.9 bootstrap provides an explicit, isolated root. The default\n    # path for 0.8.4 remains unchanged when no override is configured.\n    if os.environ.get('ARE_DATA_ROOT'):\n        return pathlib.Path(os.environ['ARE_DATA_ROOT']) / 'feedback'\n    return pathlib.Path(os.environ.get('LOCALAPPDATA', str(pathlib.Path.home()))) / 'AI Race Engineer' / 'Data' / 'feedback'


def _text(value, label, maximum):
    if not isinstance(value, str):
        raise ReportError(f'{label}: ожидается текст')
    value = value.strip()
    if not value:
        raise ReportError(f'Заполните поле «{label}»')
    if len(value) > maximum:
        raise ReportError(f'{label}: не более {maximum} символов')
    return value


def create_report(title, details, steps, app_version, base=None, diagnostics=None):
    title = _text(title, 'Краткое описание', MAX_TITLE)
    details = _text(details, 'Что произошло', MAX_DETAILS)
    steps = _text(steps, 'Как повторить', MAX_STEPS)
    app_version = _text(app_version, 'Версия', 40)
    if diagnostics is not None:
        if not isinstance(diagnostics, str) or len(diagnostics.encode('utf-8')) > 100*1024:
            raise ReportError('Диагностика слишком большая или имеет неправильный формат')
        # Only diagnostics generated from the strict, allowlisted snapshot
        # can enter the local queue and later a private Issue.
        from diagnostics import SCHEMA, format_snapshot
        try:
            diagnostic_data=json.loads(diagnostics)
            if diagnostic_data.get('schema') != SCHEMA:
                raise ValueError('schema')
            normalized=format_snapshot(diagnostic_data['context'])
            if json.loads(normalized) != diagnostic_data:
                raise ValueError('noncanonical snapshot')
        except (ValueError, KeyError, TypeError, AttributeError) as exc:
            raise ReportError('Непроверенные диагностические данные') from exc
        diagnostics = normalized
    now = datetime.datetime.now(datetime.timezone.utc).isoformat()
    receipt = 'REPORT-' + uuid.uuid4().hex[:12].upper()
    result = {
        'receipt_id': receipt,
        'created_at': now,
        'version': app_version,
        'title': title,
        'details': details,
        'steps': steps,
        'status': 'pending',
        'issue_url': None,
        'bug_code': None,
        'diagnostics': diagnostics,
        'screenshots': [],
    }
    folder = data_folder(base)
    folder.mkdir(parents=True, exist_ok=True)
    if len(list(folder.glob('REPORT-*.json'))) >= MAX_REPORTS:
        raise ReportError('Очередь отчётов заполнена. Отправьте существующие отчёты.')
    destination = folder / (receipt + '.json')
    descriptor, temporary = tempfile.mkstemp(prefix='.report-', suffix='.tmp', dir=folder)
    try:
        with os.fdopen(descriptor, 'w', encoding='utf-8') as stream:
            json.dump(result, stream, ensure_ascii=False, indent=2)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary, destination)
    finally:
        pathlib.Path(temporary).unlink(missing_ok=True)
    return result


def read_report(receipt, base=None):
    if not re.fullmatch(r'REPORT-[A-F0-9]{12}', receipt or ''):
        raise ReportError('Некорректный номер отчёта')
    file = data_folder(base) / (receipt + '.json')
    try:
        obj = json.loads(file.read_text(encoding='utf-8'))
    except (OSError, ValueError) as exc:
        raise ReportError('Отчёт не найден или повреждён') from exc
    if obj.get('receipt_id') != receipt or obj.get('status') not in STATUS:
        raise ReportError('Нарушена целостность отчёта')
    return obj


def _write_report(report, base=None):
    path = data_folder(base) / (report['receipt_id'] + '.json')
    temp = path.with_suffix('.tmp')
    try:
        temp.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
        os.replace(temp, path)
    finally:
        temp.unlink(missing_ok=True)


def list_reports(base=None, status=None):
    """List local receipts without reading personal telemetry or user profiles."""
    if status is not None and status not in STATUS:
        raise ReportError('Неизвестный статус отчёта')
    result=[]
    for path in data_folder(base).glob('REPORT-*.json'):
        try:
            item=read_report(path.stem,base)
        except ReportError:
            continue
        if status is None or item['status']==status:
            result.append(item)
    return sorted(result,key=lambda row:row['created_at'],reverse=True)



def attach_screenshots(receipt, images, base=None):
    """Save user-selected normalized PNG/JPEG shots locally for offline retry.

    The screenshot is never read from or written into telemetry SQLite.
    """
    report = read_report(receipt, base)
    if report['status'] != 'pending' or report.get('issue_url'):
        raise ReportError('Отчёт уже отправляется или отправлен')
    if not isinstance(images, (list, tuple)) or len(images) > MAX_IMAGES:
        raise ReportError('Не более трёх скриншотов')
    folder = data_folder(base) / receipt
    folder.mkdir(parents=True, exist_ok=True)
    staged = []
    new_files = []
    try:
        for index, item in enumerate(images):
            if (not isinstance(item, tuple) or len(item) != 2
                or not isinstance(item[0], bytes) or item[1] not in ('png','jpg')):
                raise ReportError('Недопустимое вложение')
            content, suffix = item
            if not 0 < len(content) <= MAX_IMAGE_BYTES:
                raise ReportError('Скриншот слишком большой')
            if suffix == 'png' and not content.startswith(bytes.fromhex('89504e470d0a1a0a')):
                raise ReportError('Некорректный PNG')
            if suffix == 'jpg' and not content.startswith(bytes.fromhex('ffd8ff')):
                raise ReportError('Некорректный JPEG')
            name = f'{index+1:02}.{suffix}'
            filename = folder / name
            if filename.is_symlink() or filename.exists():
                raise ReportError('Вложение с таким именем уже существует')
            fd, temporary = tempfile.mkstemp(prefix='.image-', dir=folder)
            try:
                with os.fdopen(fd, 'wb') as stream:
                    stream.write(content)
                    stream.flush()
                    os.fsync(stream.fileno())
                os.replace(temporary, filename)
                new_files.append(filename)
            finally:
                pathlib.Path(temporary).unlink(missing_ok=True)
            staged.append({'name': name, 'bytes': len(content),
                           'sha256': hashlib.sha256(content).hexdigest(),
                           'uploaded': False})
        report['screenshots'] = staged
        _write_report(report, base)
        return report
    except Exception:
        for filename in new_files:
            filename.unlink(missing_ok=True)
        raise



def remove_pending_screenshots(receipt, base=None):
    """User can remove local, never-uploaded screenshots before consent."""
    report = read_report(receipt, base)
    images = report.get('screenshots') or []
    if report['status'] != 'pending' or report.get('issue_url') or any(
            image.get('uploaded') for image in images):
        raise ReportError('Изображения уже были отправлены; удалить из истории GitHub нельзя')
    for image in images:
        location = data_folder(base) / receipt / image['name']
        if location.is_symlink():
            raise ReportError('Небезопасный путь вложения')
    for image in images:
        (data_folder(base) / receipt / image['name']).unlink(missing_ok=True)
    report['screenshots'] = []
    _write_report(report, base)
    return report


def _attach_private_images(report, gh, runner, base):
    """Write user-consented images to the repo's private attachment branch.

    Uses authenticated gh CLI + GitHub Contents REST API. Files stay in
    private git history; never send unless the user explicitly confirms.
    """
    images = report.get('screenshots') or []
    if not images:
        return report
    run = runner or subprocess.run
    flags = getattr(subprocess, 'CREATE_NO_WINDOW', 0) if os.name == 'nt' else 0
    for shot in images:
        if shot.get('uploaded'):
            continue
        name = shot['name']
        if not re.fullmatch(r'0[1-3]\.(?:png|jpg)', name):
            raise ReportError('Неправильное имя скриншота')
        location = data_folder(base) / report['receipt_id'] / name
        if location.is_symlink():
            raise ReportError('Скриншот не должен быть ссылкой')
        try:
            payload = location.read_bytes()
        except OSError as exc:
            raise ReportError('Локальный скриншот недоступен') from exc
        if (len(payload) != shot['bytes'] or
            hashlib.sha256(payload).hexdigest() != shot['sha256']):
            raise ReportError('Контрольная сумма скриншота не совпадает')
        remote = 'report-attachments/' + report['receipt_id'] + '/' + name
        endpoint = f'repos/{REPO}/contents/{remote}'
        # GET existing file for idempotent retries. Refuse mismatched content.
        try:
            probe = run([gh, 'api', endpoint + '?ref=' + ATTACHMENT_BRANCH],
                        capture_output=True, text=True, timeout=30, check=False,
                        creationflags=flags)
            if probe.returncode == 0:
                existing = json.loads(probe.stdout)
                if existing.get('encoding') != 'base64' or base64.b64decode(
                        existing.get('content','')) != payload:
                    raise ReportError('Удалённое вложение не совпадает с локальным')
            else:
                doc = {'message': 'feedback: private screenshot ' + report['receipt_id'],
                       'branch': ATTACHMENT_BRANCH,
                       'content': base64.b64encode(payload).decode('ascii')}
                result = run([gh, 'api', '--method', 'PUT', endpoint, '--input', '-'],
                             input=json.dumps(doc), capture_output=True, text=True,
                             timeout=60, check=False, creationflags=flags)
                if result.returncode:
                    raise ReportError('Приватная загрузка скриншота не подтверждена')
                response = json.loads(result.stdout)
                if response.get('content', {}).get('path') != remote:
                    raise ReportError('GitHub не подтвердил путь вложения')
        except (OSError, subprocess.TimeoutExpired, ValueError) as exc:
            raise ReportError('Не удалось проверить приватное вложение') from exc
        shot['uploaded'] = True
        _write_report(report, base)
    return report



def issue_body(report):
    """Only explicitly supplied fields; never attach telemetry or identifiers."""
    content = (
        '## Отчёт из AI Race Engineer\n\n'
        f'**Квитанция:** {report["receipt_id"]}\n'
        f'**Версия приложения:** {report["version"]}\n'
        f'**Создан:** {report["created_at"]}\n\n'
        '### Что произошло\n' + report['details'] + '\n\n'
        '### Шаги для воспроизведения\n' + report['steps'] + '\n\n'
    )
    if report.get('diagnostics'):
        content += ('### Подтверждённая диагностическая сводка\n\n'
                    + '```json\n' + report['diagnostics']
                    + '\n```\n\n')
    if report.get('screenshots'):
        content += '### Скриншоты (приватные вложения)\n\n'
        for shot in report['screenshots']:
            path = ('report-attachments/' + report['receipt_id'] + '/' + shot['name'])
            content += ('- [' + shot['name'] + '](https://github.com/' + REPO
                        + '/blob/' + ATTACHMENT_BRANCH + '/' + path + ')\n')
        content += '\n'
    return (content + '> Никаких SQLite, UUID, сырых данных гонок или паролей. '
            'Изображения — только с отдельным согласием пользователя.\n'
            'Официальный BUG-код будет назначен при разборе.\n')


def submit_report(receipt, base=None, gh=None, runner=None):
    """Submit once to private GitHub Issues with explicit user consent."""
    report = read_report(receipt, base)
    if report['status'] == 'submitted':
        return report
    gh = gh or shutil.which('gh')
    if not gh:
        raise ReportError(
            'Отчёт сохранён локально. Для отправки в закрытый GitHub '
            'нужен GitHub CLI и вход в аккаунт (gh auth login).')
    run = runner or subprocess.run
    # If an issue already exists after a partial upload, never create a
    # duplicate; finish uploading and update the existing Issue instead.
    existing_url = report.get('issue_url')
    if existing_url:
        _attach_private_images(report, gh, runner, base)
        if all(x.get('uploaded') for x in report.get('screenshots', [])):
            report['status'] = 'submitted'
            _write_report(report, base)
        return report
    if report.get('screenshots'):
        _attach_private_images(report, gh, runner, base)
    try:
        # Passing the body as a process argument is non-shell and never writes
        # credentials into the source. It is not a trusted secret container.
        # Avoid flashing a child gh.exe console in windowed Windows builds.
        # Test doubles and POSIX also receive the harmless zero flags.
        flags=getattr(subprocess,'CREATE_NO_WINDOW',0) if os.name=='nt' else 0
        result = run([gh, 'issue', 'create', '--repo', REPO,
                      '--title', '[Bug Report] ' + report['title'],
                      '--body', issue_body(report)],
                     capture_output=True, text=True, timeout=45,
                     check=False, creationflags=flags)
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise ReportError('GitHub недоступен. Отчёт сохранён локально.') from exc
    if result.returncode:
        # Never echo GitHub stderr: it can contain sensitive local information.
        raise ReportError('Не удалось отправить отчёт. Проверьте авторизацию GitHub CLI.')
    url = result.stdout.strip().splitlines()[-1] if result.stdout.strip() else ''
    if not re.fullmatch(r'https://github\.com/OldDubcev/AI-Race-Engineer/issues/\d+', url):
        raise ReportError('GitHub не вернул ссылку на задачу. Проверьте Issues перед повтором.')
    report['status'] = 'submitted'
    report['issue_url'] = url
    _write_report(report, base)
    return report
