"""Privacy-conscious, offline-first user bug reports.

Reports are created locally with a stable receipt ID. Remote GitHub submission
is opt-in and uses an existing authenticated GitHub CLI account; no app tokens.
No SQLite, game packets, filesystem paths, or profile UUIDs are attached.
"""
import datetime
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
MAX_TITLE = 140
MAX_DETAILS = 4000
MAX_STEPS = 3000
STATUS = {'pending', 'submitted'}


class ReportError(ValueError):
    pass


def data_folder(base=None):
    if base is not None:
        return pathlib.Path(base)
    return pathlib.Path(os.environ.get('LOCALAPPDATA', str(pathlib.Path.home()))) / 'AI Race Engineer' / 'Data' / 'feedback'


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
    return (content + '> Не включены UUID, SQLite, телеметрия или файлы. '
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
