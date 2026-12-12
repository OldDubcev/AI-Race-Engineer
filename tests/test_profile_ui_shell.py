"""Static UI guardrails for v0.6.0; GUI appearance awaits Windows user acceptance."""
import ast
import pathlib
import sys
import unittest

ROOT=pathlib.Path(__file__).resolve().parents[1]
APP=ROOT/'app'


class ProfileShellTests(unittest.TestCase):
    def test_ui_python_modules_compile(self):
        for name in ('profiles.py','ui/__init__.py','ui/theme.py','ui/onboarding.py','race.py'):
            path=APP/name
            with self.subTest(path=name):
                compile(path.read_text(encoding='utf-8'),str(path),'exec')
    def test_engineer_not_hardcoded_in_strategy(self):
        source=(APP/'strategy.py').read_text(encoding='utf-8')
        self.assertNotIn("'Владимир:'",source)
        self.assertIn("def analyse(rows, engineer_name=",source)
        race=(APP/'race.py').read_text(encoding='utf-8')
        self.assertIn("identity.engineer_name",race)
    def test_legacy_not_shown_until_user_opts_in(self):
        src=(APP/'race.py').read_text(encoding='utf-8')
        self.assertIn("legacy_visible=False",src)
        self.assertIn('elif legacy_visible and path in unassigned:',src)
        self.assertIn("text='Показать непривязанные'",src)
        self.assertIn('profile_store.owned_legacy(identity.profile_id)',src)
        self.assertIn('profile_store.unassigned_legacy()',src)
        self.assertIn('if path.is_symlink() or path.resolve().parent not in allowed:',src)
        self.assertIn('Эта Legacy-запись принадлежит другому профилю',src)
    def test_replay_and_legacy_share_nonblocking_transfer_modal(self):
        race=(APP/'race.py').read_text(encoding='utf-8')
        ui=(APP/'ui/profile_transfer.py').read_text(encoding='utf-8')
        self.assertIn("from ui.profile_transfer import run_operation",race)
        self.assertIn("rows=run_operation(r,'Загрузка гонки Replay'",race)
        self.assertIn("run_operation(r,'Экспорт записи Replay'",race)
        self.assertIn("run_operation(r,'Экспорт Legacy'",race)
        self.assertIn("run_operation(r,'Импорт Legacy'",race)
        self.assertIn('def run_operation(',ui)
        self.assertIn('threading.Thread(target=worker',ui)
        garage=(APP/'ui/onboarding.py').read_text(encoding='utf-8')
        self.assertIn("store.profile_title(person.profile_id)",garage)

    def test_replay_export_uses_selected_recording_without_loading(self):
        race=(APP/'race.py').read_text(encoding='utf-8')
        start=race.index('def export():')
        end=race.index("ttk.Button(replay_tab,text='▶ Смотреть гонку'",start)
        section=race[start:end]
        self.assertIn('chosen=selected_replay_path()',section)
        self.assertIn("state='normal' if selected_replay_path() else 'disabled'",race)
        self.assertIn("selection.bind('<<ComboboxSelected>>',update_replay_export_state)",race)
        self.assertIn("z.open(chosen.name,'w',force_zip64=True)",section)
        self.assertIn('entry.write(chunk)',section)
        self.assertNotIn('load(',section)
        self.assertIn("if archive.db and chosen == archive.path:",section)
        self.assertIn("allowed={archive.root.resolve(),RECORDINGS.resolve()}",section)
        self.assertIn("os.replace(temporary,target)",section)

    def test_replay_is_paused_while_profile_manager_is_open(self):
        race=(APP/'race.py').read_text(encoding='utf-8')
        start=race.index('def select_identity():')
        end=race.index('def lab(',start)
        self.assertIn('playing=False',race[start:end])
        self.assertIn('if replay_active:render_player()',race[start:end])
        self.assertIn('chosen=choose_profile(',race[start:end])

    def test_sqlite_export_has_time_bounded_backup(self):
        src=(APP/'profile_portability.py').read_text(encoding='utf-8')
        self.assertIn('def bounded_progress(status, remaining, total):',src)
        self.assertIn('time.monotonic() - started > 120',src)
        self.assertIn('pages=256, progress=bounded_progress',src)

    def test_large_transfers_do_not_run_on_tk_main_thread(self):
        src=(APP/'ui/profile_transfer.py').read_text(encoding='utf-8')
        self.assertIn('threading.Thread(target=worker', src)
        self.assertIn('dialog.after(100, poll)', src)
        self.assertIn("mode='indeterminate'", src)
        self.assertIn('progress=progress', src)
        garage=(APP/'ui/onboarding.py').read_text(encoding='utf-8')
        self.assertIn('store.profile_dates(person.profile_id)', garage)
        self.assertIn('store.update_profile_details(', garage)

    def test_profile_transfer_controls_live_in_garage(self):
        garage = (APP/'ui/onboarding.py').read_text(encoding='utf-8')
        race = (APP/'race.py').read_text(encoding='utf-8')
        self.assertIn("from ui.profile_transfer import export_pilot, import_pilot", garage)
        self.assertIn("def export_archive():", garage)
        self.assertIn("person = selected()", garage)
        self.assertIn("export_pilot(dialog, store, person.profile_id)", garage)
        self.assertIn("def import_archive():", garage)
        self.assertIn("reload(result['profile_id'])", garage)
        self.assertIn("text='Экспорт выбранного профиля ZIP'", garage)
        self.assertIn("text='Импорт профиля ZIP'", garage)
        self.assertNotIn("'Экспорт личного профиля ZIP'", race)
        self.assertNotIn("'Импорт профиля ZIP'", race)
        self.assertIn("'Экспорт только Legacy'", race)
        self.assertIn("'Импорт только в Legacy'", race)

    def test_recording_owner_guard_before_storing_snapshot(self):
        src=(APP/'race.py').read_text(encoding='utf-8')
        self.assertIn("profile_store.register_recording(identity.profile_id,archive.path",src)
        self.assertIn("if archive.db:",src)
        self.assertIn("archive=Archive(profile_store.recording_dir(identity.profile_id,create=True))",src)
    def test_design_token_contract(self):
        sys.path.insert(0,str(APP))
        from ui.theme import COLORS
        self.assertEqual(len(COLORS),11)
        for key in ('background','surface','surface_high','border','text','muted','blue','success','warning','danger'):
            self.assertRegex(COLORS[key],r'^#[0-9a-f]{6}$')
    def test_no_fake_rnd_or_ai(self):
        shell=(APP/'ui/onboarding.py').read_text(encoding='utf-8')
        self.assertIn('Характер инженера',shell)
        self.assertIn('Пример будущей реплики',shell)
        self.assertIn('delete_selected',shell)
        self.assertIn('show_deleted',shell)
        self.assertNotIn('chatgpt',shell.lower())
        self.assertNotIn('api_key',shell.lower())


if __name__=='__main__':unittest.main()
