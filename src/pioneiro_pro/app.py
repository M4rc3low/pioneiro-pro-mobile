from __future__ import annotations

import asyncio
from datetime import datetime, timedelta

import flet as ft
import flet_geolocator as ftg

from pioneiro_pro.database import Database
from pioneiro_pro.pages import (
    agenda_view,
    configuracoes_view,
    dashboard_view,
    estudante_detalhes_view,
    estudantes_view,
    onboarding_view,
    registrar_view,
    relatorios_view,
)
from pioneiro_pro.repositories import (
    AtividadeRepository,
    ConfiguracaoRepository,
    EstudanteRepository,
    VisitaRepository,
)
from pioneiro_pro.services import (
    AndroidNotificationService,
    BackupService,
    CronometroService,
    ExportacaoService,
    LembreteService,
    LocalSecurityService,
    NativeGeofencingService,
    ProximidadeService,
)
from pioneiro_pro.ui import app_logo


class PioneiroProApp:
    def __init__(self, page: ft.Page) -> None:
        self.page = page
        self.database = Database()
        self.database.initialize()

        self.atividades = AtividadeRepository(self.database)
        self.estudantes = EstudanteRepository(self.database)
        self.visitas = VisitaRepository(self.database)
        self.configuracoes = ConfiguracaoRepository(self.database)

        self.cronometro = CronometroService(self.database.path.with_suffix(".timer.json"))
        self.backup = BackupService(self.database)
        self.exportacao = ExportacaoService(self.atividades)
        self.lembretes = LembreteService(self.visitas)
        self.proximidade = ProximidadeService(self.estudantes, self.visitas)
        self.seguranca_local = LocalSecurityService()
        self.url_launcher = ft.UrlLauncher()
        self.geolocator = None
        self.notifications = None
        self.native_geofencing = None
        self._geofence_sync_lock = asyncio.Lock()
        self._app_em_primeiro_plano = True
        self._background_since: datetime | None = None
        self._bloqueado = False

        self.current_key = "dashboard"
        self.content = ft.Container(expand=True)
        self._lembrete_mostrado_hoje = False

        self.nav = ft.NavigationBar(
            selected_index=0,
            on_change=self._on_nav_change,
            bgcolor="#061827",
            indicator_color=ft.Colors.with_opacity(0.42, "#087CF0"),
            elevation=0,
            label_behavior=ft.NavigationBarLabelBehavior.ALWAYS_SHOW,
            destinations=[
                ft.NavigationBarDestination(
                    icon=ft.Icons.HOME_OUTLINED,
                    selected_icon=ft.Icons.HOME,
                    label="Início",
                ),
                ft.NavigationBarDestination(
                    icon=ft.Icons.ADD_CIRCLE_OUTLINE,
                    selected_icon=ft.Icons.ADD_CIRCLE,
                    label="Registrar",
                ),
                ft.NavigationBarDestination(
                    icon=ft.Icons.GROUP_OUTLINED,
                    selected_icon=ft.Icons.GROUP,
                    label="Estudantes",
                ),
                ft.NavigationBarDestination(
                    icon=ft.Icons.CALENDAR_MONTH_OUTLINED,
                    selected_icon=ft.Icons.CALENDAR_MONTH,
                    label="Agenda",
                ),
                ft.NavigationBarDestination(
                    icon=ft.Icons.BAR_CHART_OUTLINED,
                    selected_icon=ft.Icons.BAR_CHART,
                    label="Relatórios",
                ),
            ],
        )

    def mount(self) -> None:
        config = self.configuracoes.todas()

        self.page.title = "Pioneiro Pro"
        self.page.padding = 0
        self.page.bgcolor = "#061827"
        self.page.theme_mode = ft.ThemeMode.DARK
        self.page.theme = ft.Theme(
            color_scheme_seed="#18A9FF",
            scaffold_bgcolor="#061827",
            color_scheme=ft.ColorScheme(
                primary="#18A9FF",
                on_primary=ft.Colors.WHITE,
                surface="#0A2940",
                on_surface=ft.Colors.WHITE,
                outline="#7890A3",
            ),
        )
        self.page.on_app_lifecycle_state_change = self._on_lifecycle
        self._configurar_geolocalizacao()
        self.notifications = AndroidNotificationService(self.page)
        self._configurar_geofencing_nativo()

        self.page.add(
            ft.SafeArea(
                expand=True,
                content=self.content,
            )
        )

        if config.get("onboarding_concluido") == "1":
            if config.get("bloqueio_local", "0") == "1":
                self._bloqueado = True
                self._mostrar_tela_bloqueio()
                self.page.run_task(self._desbloquear_app)
            else:
                self._ativar_shell()
                self.navigate("dashboard")
                self._mostrar_lembrete_do_dia()
        else:
            self.page.appbar = None
            self.page.navigation_bar = None
            self.current_key = "onboarding"
            self.content.content = onboarding_view(
                self.configuracoes,
                on_finish=self._finalizar_onboarding,
            )
            self.page.update()

    def _configurar_geolocalizacao(self) -> None:
        if self.page.platform == ft.PagePlatform.ANDROID:
            config = ftg.GeolocatorAndroidConfiguration(
                accuracy=ftg.GeolocatorPositionAccuracy.HIGH,
                distance_filter=50,
                interval_duration=ft.Duration(seconds=30),
                foreground_notification_config=ftg.ForegroundNotificationConfiguration(
                    notification_title="Pioneiro Pro",
                    notification_text="Monitorando estudantes e revisitas próximas",
                    notification_channel_name="Localização do Pioneiro Pro",
                    notification_set_ongoing=True,
                ),
            )
        elif self.page.platform == ft.PagePlatform.IOS:
            config = ftg.GeolocatorIosConfiguration(
                accuracy=ftg.GeolocatorPositionAccuracy.HIGH,
                distance_filter=50,
                allow_background_location_updates=False,
                pause_location_updates_automatically=True,
                show_background_location_indicator=False,
            )
        else:
            config = ftg.GeolocatorConfiguration(
                accuracy=ftg.GeolocatorPositionAccuracy.HIGH,
                distance_filter=50,
            )

        self.geolocator = ftg.Geolocator(
            configuration=config,
            on_position_change=(
                None
                if self.page.platform in (ft.PagePlatform.ANDROID, ft.PagePlatform.IOS)
                else self._on_position_change
            ),
            on_error=self._on_location_error,
        )
        self.page.services.append(self.geolocator)

    def _configurar_geofencing_nativo(self) -> None:
        if self.page.platform not in (ft.PagePlatform.ANDROID, ft.PagePlatform.IOS):
            return

        self.native_geofencing = NativeGeofencingService()
        self.page.services.append(self.native_geofencing)
        self.page.run_task(self._inicializar_geofencing_nativo)

    async def _inicializar_geofencing_nativo(self) -> None:
        if self.native_geofencing is None:
            return

        try:
            await self.native_geofencing.initialize()
            await self._sincronizar_geofences_nativos()

            if self.page.platform == ft.PagePlatform.ANDROID and await self.native_geofencing.is_background_restricted():
                self.page.show_dialog(
                    ft.SnackBar(
                        content=ft.Text(
                            "O Android restringiu o Pioneiro Pro em segundo plano. "
                            "Os avisos de proximidade podem não chegar até essa restrição "
                            "ser removida nas configurações de bateria."
                        ),
                        show_close_icon=True,
                    )
                )

            await self._processar_geofence_pendente()
        except Exception as exc:
            if self.configuracoes.obter("proximidade_ativa", "0") == "1":
                self.page.show_dialog(
                    ft.SnackBar(
                        content=ft.Text(
                            f"Não foi possível iniciar os avisos nativos de proximidade: {exc}"
                        ),
                        show_close_icon=True,
                    )
                )

    def _agendar_sync_geofences(self) -> None:
        if self.native_geofencing is not None:
            self.page.run_task(self._sincronizar_geofences_nativos)

    async def _sincronizar_geofences_nativos(self) -> None:
        if self.native_geofencing is None:
            return

        async with self._geofence_sync_lock:
            try:
                if self.configuracoes.obter("proximidade_ativa", "0") != "1":
                    await self.native_geofencing.clear_regions()
                    return

                limite = 20 if self.page.platform == ft.PagePlatform.IOS else 100
                await self.native_geofencing.sync_regions(
                    self.proximidade.regioes_geofence(limite)
                )
            except Exception:
                if not self._bloqueado and self.configuracoes.obter("proximidade_ativa", "0") == "1":
                    self.page.show_dialog(ft.SnackBar(
                        content=ft.Text("Não foi possível atualizar os locais monitorados. Confira as permissões de localização e notificações."),
                        show_close_icon=True,
                    ))

    async def _processar_geofence_pendente(self) -> None:
        if self.native_geofencing is None:
            return

        if self._bloqueado or self.configuracoes.obter("proximidade_ativa", "0") != "1":
            return

        try:
            evento = await self.native_geofencing.consume_last_event()
        except Exception:
            return
        if not evento:
            return

        latitude = evento.get("latitude")
        longitude = evento.get("longitude")
        if latitude is None or longitude is None:
            return

        rota_url = self.proximidade.url_google_maps(
            float(latitude),
            float(longitude),
        )
        nome = evento.get("nome") or "Contato"

        async def abrir_rota(_):
            await self.url_launcher.launch_url(
                rota_url,
                mode=ft.LaunchMode.EXTERNAL_APPLICATION,
            )

        self.page.show_dialog(
            ft.SnackBar(
                content=ft.Text(f"{nome} está próximo."),
                action="Como chegar",
                on_action=abrir_rota,
                show_close_icon=True,
            )
        )

    def _on_location_error(self, event) -> None:
        # A permissão é solicitada quando o usuário salva a localização
        # de um estudante. Até lá, erros de localização são silenciosos.
        return

    def _on_position_change(self, event) -> None:
        config = self.configuracoes.todas()
        if self._bloqueado or config.get("proximidade_ativa", "0") != "1":
            return

        encontrados = self.proximidade.verificar(
            float(event.position.latitude),
            float(event.position.longitude),
        )
        if not encontrados:
            return

        item = encontrados[0]
        for outro in encontrados[1:]:
            self.proximidade.liberar_alerta(str(outro["chave"]))
        distancia = item["distancia_m"]
        texto = f'{item["nome"]} está a aproximadamente {distancia} m.'

        latitude = float(item["latitude"])
        longitude = float(item["longitude"])
        rota_url = self.proximidade.url_google_maps(latitude, longitude)

        async def abrir_rota(_):
            await self.url_launcher.launch_url(
                rota_url,
                mode=ft.LaunchMode.EXTERNAL_APPLICATION,
            )

        if not self._app_em_primeiro_plano and self.notifications is not None:
            self.page.run_task(self._notificar_proximidade_android, item)
            return

        self.page.show_dialog(
            ft.SnackBar(
                content=ft.Text(texto),
                action="Como chegar",
                on_action=abrir_rota,
                show_close_icon=True,
            )
        )

    def _mostrar_tela_bloqueio(self) -> None:
        self.page.appbar = None
        self.page.navigation_bar = None
        self.content.content = ft.Container(
            expand=True,
            alignment=ft.Alignment.CENTER,
            padding=24,
            content=ft.Column(
                tight=True,
                horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                spacing=16,
                controls=[
                    app_logo(84, 24),
                    ft.Text(
                        "Pioneiro Pro bloqueado",
                        size=24,
                        weight=ft.FontWeight.BOLD,
                    ),
                    ft.Text(
                        "Use a biometria, PIN, senha ou padrão do aparelho para continuar.",
                        text_align=ft.TextAlign.CENTER,
                        color=ft.Colors.GREY_500,
                    ),
                    ft.FilledButton(
                        "Desbloquear",
                        icon=ft.Icons.LOCK_OPEN_OUTLINED,
                        on_click=self._desbloquear_app,
                    ),
                ],
            ),
        )
        self.page.update()

    async def _desbloquear_app(self, _=None) -> None:
        if not self._bloqueado:
            return

        autenticado = await self.seguranca_local.authenticate(
            "Desbloqueie o Pioneiro Pro para acessar seus dados."
        )
        if not autenticado:
            return

        self._bloqueado = False
        self._background_since = None
        self._ativar_shell()
        self.navigate("dashboard")
        self._mostrar_lembrete_do_dia()
        if self.native_geofencing is not None:
            await self._processar_geofence_pendente()

    def _ativar_shell(self) -> None:
        self.page.navigation_bar = self.nav
        self.page.appbar = ft.AppBar(
            toolbar_height=62,
            bgcolor="#061827",
            elevation=0,
            title=ft.Row(
                spacing=10,
                controls=[
                    app_logo(38, 12),
                    ft.Column(
                        spacing=0,
                        controls=[
                            ft.Text(
                                "Pioneiro Pro",
                                size=17,
                                weight=ft.FontWeight.BOLD,
                                color=ft.Colors.WHITE,
                            ),
                            ft.Text(
                                "Mais organização para servir Jeová",
                                size=10,
                                color="#9CB3C5",
                            ),
                        ],
                    ),
                ],
            ),
            center_title=False,
            actions=[
                ft.IconButton(
                    icon=ft.Icons.SETTINGS_OUTLINED,
                    icon_color="#9CB3C5",
                    tooltip="Configurações",
                    on_click=lambda _: self.navigate("configuracoes"),
                )
            ],
        )

    def _finalizar_onboarding(self) -> None:
        self._ativar_shell()
        self.navigate("dashboard")
        self._mostrar_lembrete_do_dia()

    async def _notificar_proximidade_android(self, item: dict) -> None:
        enviado = await self.notifications.show_proximity(item)
        if not enviado:
            self.proximidade.liberar_alerta(str(item["chave"]))

    def _on_lifecycle(self, event: ft.AppLifecycleStateChangeEvent) -> None:
        foreground_states = {
            ft.AppLifecycleState.RESUME,
            ft.AppLifecycleState.SHOW,
            ft.AppLifecycleState.RESTART,
        }
        self._app_em_primeiro_plano = event.state in foreground_states

        if not self._app_em_primeiro_plano:
            if (
                not self._bloqueado
                and self.configuracoes.obter("bloqueio_local", "0") == "1"
            ):
                self._background_since = datetime.now()
            return

        if (
            not self._bloqueado
            and self._background_since is not None
            and self.configuracoes.obter("bloqueio_local", "0") == "1"
            and datetime.now() - self._background_since >= timedelta(seconds=30)
        ):
            self._bloqueado = True
            self._mostrar_tela_bloqueio()
            self.page.run_task(self._desbloquear_app)
            return

        self._background_since = None
        if not self._bloqueado:
            self._mostrar_lembrete_do_dia(force=True)
            if self.native_geofencing is not None:
                self.page.run_task(self._processar_geofence_pendente)

    def _mostrar_lembrete_do_dia(self, force: bool = False) -> None:
        if self._lembrete_mostrado_hoje and not force:
            return

        itens = self.lembretes.compromissos_para_lembrar()
        mensagem = self.lembretes.mensagem_pendente()
        if not mensagem:
            return

        self._lembrete_mostrado_hoje = True
        self.lembretes.marcar_exibidos(itens)
        self.page.show_dialog(
            ft.SnackBar(
                content=ft.Text(mensagem),
                action="Ver agenda",
                on_action=lambda _: self.navigate("agenda"),
                show_close_icon=True,
            )
        )

    def _on_nav_change(self, event: ft.Event[ft.NavigationBar]) -> None:
        index = event.control.selected_index or 0
        keys = ["dashboard", "registrar", "estudantes", "agenda", "relatorios"]
        self.navigate(keys[index], update_nav=False)

    def _dados_restaurados(self) -> None:
        config = self.configuracoes.todas()
        self.page.theme_mode = ft.ThemeMode.DARK
        self._agendar_sync_geofences()
        self.navigate("dashboard")

    def navigate(self, key: str, update_nav: bool = True, **kwargs) -> None:
        self.current_key = key

        if key == "dashboard":
            control = dashboard_view(
                self.atividades,
                self.estudantes,
                self.visitas,
                self.configuracoes,
                self.navigate,
                page=self.page,
                cronometro=self.cronometro,
                is_visible=lambda: self.current_key == "dashboard",
            )
        elif key == "registrar":
            control = registrar_view(
                page=self.page,
                atividades=self.atividades,
                cronometro=self.cronometro,
                is_visible=lambda: self.current_key == "registrar",
                on_saved=lambda: self.navigate("dashboard"),
            )
        elif key == "estudantes":
            control = estudantes_view(
                self.estudantes,
                on_open=lambda estudante_id: self.navigate(
                    "estudante_detalhes",
                    estudante_id=estudante_id,
                ),
            )
        elif key == "estudante_detalhes":
            estudante_id = int(kwargs.get("estudante_id", 0))
            control = estudante_detalhes_view(
                estudante_id=estudante_id,
                estudantes=self.estudantes,
                visitas=self.visitas,
                geolocator=self.geolocator,
                on_back=lambda: self.navigate("estudantes"),
                on_deleted=lambda: self.navigate("estudantes"),
                on_geofence_changed=self._agendar_sync_geofences,
            )
        elif key == "agenda":
            control = agenda_view(
                self.visitas,
                self.estudantes,
                self.geolocator,
                on_geofence_changed=self._agendar_sync_geofences,
            )
        elif key == "relatorios":
            control = relatorios_view(
                self.atividades,
                self.configuracoes,
                self.exportacao,
                on_changed=lambda: self.navigate("relatorios"),
            )
        elif key == "configuracoes":
            control = configuracoes_view(
                self.page,
                self.configuracoes,
                self.backup,
                self.exportacao,
                self.geolocator,
                self.seguranca_local,
                self.native_geofencing,
                self._agendar_sync_geofences,
                self._dados_restaurados,
            )
        else:
            key = "dashboard"
            self.current_key = key
            control = dashboard_view(
                self.atividades,
                self.estudantes,
                self.visitas,
                self.configuracoes,
                self.navigate,
                page=self.page,
                cronometro=self.cronometro,
                is_visible=lambda: self.current_key == "dashboard",
            )

        self.content.content = control

        if update_nav:
            nav_indexes = {
                "dashboard": 0,
                "registrar": 1,
                "estudantes": 2,
                "estudante_detalhes": 2,
                "agenda": 3,
                "relatorios": 4,
            }
            if key in nav_indexes:
                self.nav.selected_index = nav_indexes[key]

        self.page.update()
