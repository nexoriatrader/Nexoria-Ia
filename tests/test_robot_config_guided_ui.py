"""Guided NEXORA configuration: educational copy and step navigation contract.

Tests forbid modifications to backend order execution and verify the existing
form controls survive the UI rearrangement. No live trading is performed.
"""
from html.parser import HTMLParser
from pathlib import Path
import shutil
import subprocess

SOURCE = (Path(__file__).resolve().parents[1] / "app" / "index.html").read_text(
    encoding="utf-8"
)


class Tags(HTMLParser):
    def __init__(self):
        super().__init__()
        self.ids = []
        self.tags = []

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        self.tags.append((tag, attrs))
        if "id" in attrs:
            self.ids.append(attrs["id"])


def config_source():
    return SOURCE.split('<section id="robot-config" class="hidden">', 1)[1].split(
        '</section>', 1
    )[0]


def test_guided_configuration_has_five_visible_steps_and_preserves_legacy_group():
    panel = config_source()
    parsed = Tags()
    parsed.feed(SOURCE)
    assert len(parsed.ids) == len(set(parsed.ids))
    assert panel.count('class="auto-step"') == 7
    assert panel.count('data-nx-wizard="') == 5
    assert 'data-nx-wizard="1"' not in panel
    assert 'data-nx-wizard="2" aria-current="step">Conta' in panel
    assert 'Etapa 1 de 5' in panel
    assert 'As cinco etapas do guia' in panel
    assert 'Vamos conhecer as configurações?' not in panel
    assert 'if(number===1||number===4){group.hidden=true;group.inert=true;}' in SOURCE
    assert 'class="nx-guide-current"' in panel
    assert 'id="autoWizardTitle"' in panel
    assert 'id="autoWizardHint"' in panel
    assert 'id="autoWizardProgress" role="status" aria-live="polite"' in panel
    assert 'id="autoWizardTrack" role="progressbar"' in panel
    assert 'aria-valuemax="5" aria-valuenow="1"' in panel
    assert "Um passo de cada vez" in panel
    assert "Navegar ou salvar preferências não liga o robô" in panel
    assert "Treinamento usa saldo fictício" in SOURCE
    assert 'id="autoWizardBack"' in panel
    assert 'id="autoWizardNext"' in panel
    assert 'class="nx-guide-save-note"' in panel
    assert 'id="autoConfigSummary"' in panel


def test_advanced_and_new_options_are_retained_without_becoming_default():
    panel = config_source()
    for name in ("autoMarket", "autoMode", "autoStrategy"):
        assert f'name="{name}"' in panel
    for field in (
        "autoRealAccount",
        "autoStake", "autoWin", "autoLoss", "autoPayout", "autoMg",
        "autoMgSettings", "autoCycles", "autoCycleSettings", "autoCycleMultiplier",
        "autoSaveButton", "autoConfigFeedback",
    ):
        assert f'id="{field}"' in panel
    assert 'id="autoAdvancedOptions"' in panel
    assert '<details class="nx-guide-advanced" id="autoAdvancedOptions">' in panel
    assert 'Opções avançadas e de alto risco' in panel
    assert 'id="autoMg"' in panel.split('id="autoAdvancedOptions"', 1)[1].split('</details>', 1)[0]
    assert 'id="autoCycles"' in panel.split('id="autoAdvancedOptions"', 1)[1].split('</details>', 1)[0]
    assert 'id="autoIndicators"' not in panel
    assert 'id="automationSymbols"' not in panel
    assert 'id="autoDirection"' not in panel
    assert 'Quais ativos deseja acompanhar?' not in panel
    assert 'Direção das entradas' not in panel
    assert 'direção configurável' not in panel
    assert "Indicadores selecionados" not in panel
    assert "O que significam os indicadores?" not in panel
    assert 'id="learningIndicatorsSection"' not in SOURCE
    assert 'input type="radio" name="autoMode" value="demo" checked' in panel
    assert 'input type="radio" name="autoMode" value="real"' in panel
    assert 'onclick="saveAutomationProfile()"' in panel
    assert 'onclick="go(\'dashboard\')"' in panel
    assert 'onclick="changeAutomationWizardStep(-1)"' in panel
    assert 'onclick="changeAutomationWizardStep(1)"' in panel
    assert 'onclick="applyAutomationPreset(\'conservative\')"' in panel
    assert 'onclick="applyAutomationPreset(\'aggressive\')"' in panel
    assert 'onclick="applyAutomationPreset(\'custom\')"' in panel


def test_visual_skin_scoped_and_broker_guards_remain():
    header = SOURCE.split("</head>", 1)[0]
    assert header.count("<style>") == header.count("</style>")
    assert "/* Guided settings information layer" in header
    assert "#robot-config .nx-guide-path" in header
    assert "#robot-config .nx-guide-advanced" in header
    assert "#robot-config .nx-guide-explainer" in header
    assert "max-width:600px" in header
    assert "prefers-reduced-motion:reduce" in header
    # No transaction handling or broker endpoints introduced by the visual CSS.
    skin = header.split("/* Guided settings information layer", 1)[1].split(
        "</style>", 1
    )[0]
    for forbidden in ("fetch(", "onclick=", "/api/autopilot/start",
                      "/api/autopilot/stop"):
        assert forbidden not in skin
    for path in ("/api/automation/profile", "/api/autopilot/start",
                 "/api/autopilot/stop"):
        assert path in SOURCE
    assert "/api/onboarding/config" not in SOURCE
    assert "panel_mode:'strategies'" in SOURCE
    assert "panel_mode:'manual'" in SOURCE
    assert "if(!await askRobotStartConfirmation(profile,risk))return;" in SOURCE
    assert "if(!health.real_orders_enabled)" in SOURCE


def test_forex_expiry_control_only_exposes_fixed_m15():
    if not shutil.which("node"):
        return
    source = SOURCE.split("function isForexExperimentalStrategy", 1)[1].split(
        "async function changeAutomationAccount", 1
    )[0]
    script = "function isForexExperimentalStrategy" + source
    runtime = r"""
const radios={autoMarket:'derived',autoStrategy:'pulso_v2',autoMode:'demo'};
const options=['0','1','3','5','15'].map(value=>({value,hidden:false,disabled:false}));
const nodes={
 autoExpiry:{value:'5',disabled:false,options},
 forexStrategyDisclosure:{hidden:true},
 autoExpiryLabel:{textContent:''},autoExpiryHelp:{textContent:''}
};
const strategyLabels=[{classList:{toggle(name,value){this.hidden=value}}}];
const $=id=>nodes[id];
const automationRadio=name=>radios[name];
function setAutomationRadio(name,value){radios[name]=value}
const document={
 querySelectorAll(selector){
  if(selector==='[data-forex-experimental-strategy]')return strategyLabels;
  throw Error('Unexpected selector '+selector);
 }
};
"""
    checks = r"""
syncAutomationStrategyChoices();
if(nodes.autoExpiry.disabled||options.some(option=>option.hidden||option.disabled))
 throw Error('Non-Forex durations should stay available');
radios.autoMarket='forex';syncAutomationStrategyChoices();
if(nodes.autoExpiry.value!=='15'||!nodes.autoExpiry.disabled)
 throw Error('Forex must be locked to M15');
if(options.filter(option=>!option.hidden).map(option=>option.value).join(',')!=='15')
 throw Error('Forex must expose only M15');
if(options.some(option=>option.value!=='15'&&!option.disabled))
 throw Error('Other Forex durations must be disabled');
if(!nodes.autoExpiryLabel.textContent.includes('Forex')||
   !nodes.autoExpiryHelp.textContent.includes('M15'))
 throw Error('Forex fixed-duration explanation missing');
radios.autoMarket='derived';syncAutomationStrategyChoices();
if(nodes.autoExpiry.disabled||options.some(option=>option.hidden||option.disabled))
 throw Error('Non-Forex duration choices were not restored');
"""
    result = subprocess.run(
        ["node", "-e", runtime + script + checks],
        capture_output=True, text=True, timeout=15, check=False,
    )
    assert result.returncode == 0, result.stderr


def test_navigation_updates_only_visual_progress_with_correct_bounds():
    if not shutil.which("node"):
        return
    source = SOURCE.split("const automationGuideDescriptions=[", 1)[1].split(
        "function changeAutomationWizardStep(delta){", 1
    )[0]
    script = "const automationGuideDescriptions=[" + source
    runtime = r"""
let autoWizardStep=2;
const stepElements=Array.from({length:7},(_,i)=>({
  dataset:{wizardStep:String(i+1)},hidden:false
}));
const stepMarkers=[2,3,5,6,7].map(step=>({
  dataset:{nxWizard:String(step)},
  attrs:{},setAttribute(k,v){this.attrs[k]=v},
  removeAttribute(k){delete this.attrs[k]}
}));
const nodes=new Map();
const $=id=>{
 if(!nodes.has(id))nodes.set(id,{
  textContent:'',hidden:false,style:{},attrs:{},
  setAttribute(k,v){this.attrs[k]=v}
 });
 return nodes.get(id);
};
const document={
 querySelectorAll(q){
  if(q==='.auto-wizard-step')return stepElements;
  if(q==='[data-nx-wizard]')return stepMarkers;
  throw Error('Unexpected selector '+q);
 }
};
"""
    checks = r"""
setAutomationWizardStep(4);
if(autoWizardStep!==5)throw Error('Asset step was not skipped');
if(stepElements.filter(x=>!x.hidden).length!==1 ||stepElements[4].hidden)
 throw Error('More than one visible step');
if($('autoWizardTrack').attrs['aria-valuenow']!=='3')throw Error('ARIA not updated');
if(stepMarkers[2].attrs['aria-current']!=='step')throw Error('Current step not announced');
if(stepMarkers[3].attrs['aria-current'])throw Error('Next step incorrectly current');
if($('autoWizardTitle').textContent!=='Aprenda sobre análise')
 throw Error('Incorrect description');
setAutomationWizardStep(7);
if(!$('autoWizardNext').hidden || $('autoWizardBack').hidden)
 throw Error('End of guide controls incorrect');
setAutomationWizardStep(0);
if(autoWizardStep!==2 || !$('autoWizardBack').hidden ||
 $('autoWizardNext').hidden)throw Error('Lower clamp failed');
if(!stepElements[0].hidden || stepElements[1].hidden)throw Error('Intro must stay hidden');
if($('autoWizardProgress').textContent!=='Etapa 1 de 5')throw Error('First step progress');
if(stepMarkers[0].attrs['aria-current']!=='step')throw Error('Conta not current');
setAutomationWizardStep(500);
if(autoWizardStep!==7 || $('autoWizardProgress').textContent!=='Etapa 5 de 5')throw Error('Upper clamp failed');
"""
    result = subprocess.run(
        ["node", "-e", runtime + script + checks],
        capture_output=True, text=True, timeout=15, check=False,
    )
    assert result.returncode == 0, result.stderr


def test_review_explains_existing_parameters_without_saving_automatically():
    summary = SOURCE.split("function renderAutomationSummary(){", 1)[1].split(
        "async function loadAutomationProfile(){", 1
    )[0]
    for expression in (
        "Conta:", "Mercado:", "Análise:", "Duração:", "Valor por entrada:",
        "Limites registrados:", "Payout mínimo informado:",
        "Opções avançadas:", "Treinamento · saldo fictício",
    ):
        assert expression in summary
    assert "Indicadores complementares:" not in summary
    for forbidden in ("fetch(", "req(", "POST", "saveAutomationProfile("):
        assert forbidden not in summary
    assert "node.textContent=[" in summary
    assert "].join('\\n');" in summary


def test_profile_loading_locks_controls_until_async_hydration_finishes():
    helper = SOURCE.split("function setAutomationProfileLoading(loading){", 1)[1].split(
        "async function loadAutomationProfile(){", 1
    )[0]
    loader = SOURCE.split("async function loadAutomationProfile(){", 1)[1].split(
        "async function saveAutomationProfile(){", 1
    )[0]
    assert loader.index("setAutomationProfileLoading(true)") < loader.index(
        "await req('/api/automation/profile?panel_mode='")
    assert "if(!isCurrentLoad())return;" in loader
    script = "function setAutomationProfileLoading(loading){" + helper
    runtime = r"""
let automationProfileLoading=false,automationProfileLoadingStates=null;
let configurationPanelMode='strategies',syncCount=0;
const controls=[{disabled:false},{disabled:true},{disabled:false}];
const attrs=new Set();
const card={querySelectorAll(){return controls},setAttribute(k){attrs.add(k)},
 removeAttribute(k){attrs.delete(k)}};
const feedback={textContent:''};
const $=id=>id==='automationConfigCard'?card:feedback;
const operationMode=()=>configurationPanelMode;
function syncAutomationStrategyChoices(){syncCount++}
"""
    checks = r"""
setAutomationProfileLoading(true);
if(!controls.every(control=>control.disabled))throw Error('controls were not locked');
if(!attrs.has('aria-busy')||!feedback.textContent.includes('Carregando'))
 throw Error('loading state was not announced');
setAutomationProfileLoading(false);
if(controls[0].disabled||!controls[1].disabled||controls[2].disabled)
 throw Error('previous disabled states were not restored');
if(attrs.has('aria-busy')||automationProfileLoading||automationProfileLoadingStates!==null)
 throw Error('loading state was not cleared');
if(syncCount!==1)throw Error('market-specific controls were not refreshed');
"""
    result = subprocess.run(
        ["node", "-e", runtime + script + checks],
        capture_output=True, text=True, timeout=15, check=False,
    )
    assert result.returncode == 0, result.stderr


def test_async_preset_does_not_overwrite_edits_made_during_balance_lookup():
    preset = SOURCE.split("async function applyAutomationPreset(mode){", 1)[1].split(
        "document.querySelectorAll('#robot-config input,#robot-config select').forEach", 1
    )[0]
    script = "async function applyAutomationPreset(mode){" + preset
    runtime = r"""
let automationFormRevision=0,automationProfileSaved=true;
let autoPresetApplying=false,autoPresetMode='custom';
const radios={autoMode:'demo',autoStrategy:'pulso_v2'};
const nodes={autoStake:{value:'1.00'},autoWin:{value:'2.00'},autoLoss:{value:'3.00'},
 autoPayout:{value:'88'},autoMg:{checked:false},autoGales:{value:'1'},
 autoMultiplier:{value:'2.00'},autoCycles:{value:'0'},autoCycleMultiplier:{value:'2.00'}};
const $=id=>nodes[id];
const automationRadio=name=>radios[name];
const setAutomationRadio=(name,value)=>{radios[name]=value};
let resolveBalance;
const presetBalance=()=>new Promise(resolve=>{resolveBalance=resolve});
const setAutomationPresetMode=(mode,notice)=>{autoPresetMode=mode;lastNotice=notice};
let lastNotice='';
const toggleAutomationProgressions=()=>{};
const clearAutomationErrors=()=>{};
const renderAutomationSummary=()=>{};
const presetMoney=value=>Number(value).toFixed(2);
const money=value=>String(value);
"""
    checks = r"""
(async()=>{
 const pending=applyAutomationPreset('conservative');
 radios.autoMarket='forex';radios.autoStrategy='trend';nodes.autoStake.value='7.00';
 automationFormRevision++;
 resolveBalance(1000);
 await pending;
 if(radios.autoMarket!=='forex'||radios.autoStrategy!=='trend')
  throw Error('user market or strategy selection was overwritten');
 if(nodes.autoStake.value!=='7.00')throw Error('user-edited stake was overwritten');
 if(autoPresetMode!=='custom'||automationProfileSaved)
  throw Error('stale preset was marked as applied/saved');
 if(!lastNotice.includes('alterações foram mantidas'))
  throw Error('user was not told that the preset was cancelled');
})().catch(error=>{console.error(error);process.exitCode=1});
"""
    result = subprocess.run(
        ["node", "-e", runtime + script + checks],
        capture_output=True, text=True, timeout=15, check=False,
    )
    assert result.returncode == 0, result.stderr


def test_profile_save_payload_uses_the_market_and_strategy_selected_in_the_wizard():
    save = SOURCE.split("async function saveAutomationProfile(){", 1)[1].split(
        "const MANUAL_SIGNAL_API=", 1
    )[0]
    script = "async function saveAutomationProfile(){" + save
    runtime = r"""
let configurationPanelMode='strategies',automationProfileSaved=false;
let autoPresetMode='custom',activePanelMode=null,savedPayload=null;
const radios={autoMode:'demo',autoMarket:'forex',autoStrategy:'fx_pullback_m15'};
const nodes={autoConfigFeedback:{textContent:''},autoSaveButton:{disabled:false},
 autoStake:{value:'3.25'},autoWin:{value:'12.00'},autoLoss:{value:'7.00'},
 autoPayout:{value:'90'},autoExpiry:{value:'15'},autoMg:{checked:false},
 autoCycles:{value:'0'},autoGales:{value:'0'},autoMultiplier:{value:'2.00'},
 autoCycleMultiplier:{value:'2.00'},autoRealAccount:{value:''}};
const $=id=>nodes[id];
const automationRadio=name=>radios[name];
const operationMode=()=>configurationPanelMode==='manual'?'manual':'strategies';
const validateAutomationSettings=()=>true;
const renderAutomationSummary=()=>{};
const fail=()=>{};const go=()=>{};
async function req(path,options={}){
 if(path.startsWith('/api/status?'))return {running:false,active_panel_mode:null};
 if(path==='/api/automation/profile'){savedPayload=JSON.parse(options.body);return {saved:true};}
 throw Error('unexpected path '+path);
}
"""
    checks = r"""
(async()=>{
 await saveAutomationProfile();
 if(savedPayload.market!=='forex'||savedPayload.strategy!=='fx_pullback_m15')
  throw Error('selected market/strategy were replaced by defaults');
 if(savedPayload.expiry_minutes!==15)
  throw Error('selected Forex strategy did not retain M15');
})().catch(error=>{console.error(error);process.exitCode=1});
"""
    result = subprocess.run(
        ["node", "-e", runtime + script + checks],
        capture_output=True, text=True, timeout=15, check=False,
    )
    assert result.returncode == 0, result.stderr


def test_manual_mode_reuses_risk_settings_but_skips_strategy_asset_steps():
    panel = config_source()
    assert 'name="operationMode"' not in panel
    assert 'id="configPanelTitle"' in panel
    assert 'Nexora Estratégias · configuração completa' in SOURCE
    assert 'Nexora Manual · configuração completa' in SOURCE
    assert 'operation_mode:panelMode' in SOURCE
    assert "req('/api/automation/profile?panel_mode='+encodeURIComponent(panelMode))" in SOURCE
    assert "if(operationMode()!=='manual')check('autoMarket'" in SOURCE
    profile_loader = SOURCE.split("async function loadAutomationProfile(){", 1)[1].split(
        "async function saveAutomationProfile(){", 1
    )[0]
    manual_load = profile_loader.split("if(operationMode()==='manual'){", 1)[1].split(
        "setAutomationRadio('autoMarket'", 1
    )[0]
    assert 'automationSelected.clear();toggleAutomationProgressions()' in manual_load
    assert 'Até cinco instrumentos disponíveis do mercado escolhido' in SOURCE
    assert "symbols:[]" in SOURCE
    assert "direction:'AUTO'" in SOURCE
    assert 'req(\'/api/automation/catalogue?' not in manual_load
    assert 'autoStake' in panel and 'autoWin' in panel and 'autoLoss' in panel
    assert 'id="autoMg"' in panel and 'id="autoCycles"' in panel
    assert '#robot-config.manual-mode [data-strategy-only]' in SOURCE
    assert "...(operationMode()==='manual'?[]:[['autoPayout',0,200,'Payout mínimo']])" in SOURCE
    assert 'data-wizard-step="3"' in SOURCE
    assert 'data-wizard-step="4"' in SOURCE
    assert 'data-wizard-step="5"' in SOURCE


def test_manual_signal_card_uses_readonly_preview_and_explicit_queue_transitions():
    assert 'id="manualSignalsCard"' in SOURCE
    for field in ('manualMarket', 'manualDay', 'manualTimezone', 'manualSignalText'):
        assert f'id="{field}"' in SOURCE
    assert 'value="America/Sao_Paulo" selected>Brasília (UTC−03:00) · padrão' in SOURCE
    assert 'M15 é a duração do contrato a partir da aceitação da compra' in SOURCE
    assert 'Cada sinal só é tentado no minuto indicado' in SOURCE
    assert 'sinais vencidos nunca são recuperados' in SOURCE
    assert "state:'/api/manual-signals/status'" in SOURCE
    assert "preview:'/api/manual-signals/preview'" in SOURCE
    assert "confirm:'/api/manual-signals/confirm'" in SOURCE
    assert "body:JSON.stringify({...manualSignalsPreview.payload,idempotency_key:idempotency.key})" in SOURCE
    assert "MANUAL_IDEMPOTENCY_STORAGE_KEY='nexora.manual.confirmation-keys.v1'" in SOURCE
    assert 'localStorage.getItem(MANUAL_IDEMPOTENCY_STORAGE_KEY)' in SOURCE
    assert 'localStorage.setItem(MANUAL_IDEMPOTENCY_STORAGE_KEY,JSON.stringify(entries))' in SOURCE
    assert 'item.local_date&&item.local_time' in SOURCE
    assert 'item.timezone_name,marketLabel' in SOURCE
    assert 'SCHEDULE_DEMO_MANUAL_SIGNALS' not in SOURCE
    assert "req('/api/autopilot/start'" in SOURCE
    assert "body:JSON.stringify({panel_mode:'manual'})" in SOURCE
    assert "body:JSON.stringify({panel_mode:'manual',confirm:startConfirm})" in SOURCE
    assert 'Sinais pendentes serão preservados na fila' in SOURCE
    assert 'contratos já enviados continuarão na Deriv; nada será apagado ou cancelado' in SOURCE
    assert 'id="manualCancelButton"' in SOURCE and '>DESAGENDAR LISTA</button>' in SOURCE
    assert "cancel:'/api/manual-signals/cancel'" in SOURCE
    assert 'function cancelManualSignals()' in SOURCE
    assert 'manualActivateButton' not in SOURCE
    assert 'activateManualSignals' not in SOURCE
    assert 'Reativar execução pausada' not in SOURCE
    assert "activePanelMode==='strategies'" in SOURCE
    assert "activePanelMode==='manual'" in SOURCE
    assert 'state?.persisted_status||state?.status||state?.run_status' in SOURCE
    assert 'const listComplete=Boolean(state?.list_completed||run===\'COMPLETED\')' in SOURCE
    assert "manualPauseButton').textContent='DESLIGAR ROBÔ'" in SOURCE
    assert 'LISTA CONCLUÍDA' in SOURCE
    assert 'a operação atual continuará até a liquidação oficial' in SOURCE
    assert 'Desligar o robô Nexora Manual?' in SOURCE


def test_manual_dashboard_uses_compact_nexora_cards_without_losing_controls():
    manual = SOURCE.split('<section id="manual-dashboard"', 1)[1].split(
        '<section id="results"', 1
    )[0]
    for structure in (
        'class="manual-command"',
        'class="manual-overview-grid"',
        'class="manual-workspace-grid"',
        'class="manual-panel-card manual-composer-card"',
        'class="manual-panel-card manual-schedule-card"',
        'class="manual-panel-card manual-queue-card"',
        'role="status" aria-live="polite"',
    ):
        assert structure in manual
    for control in (
        'manualPanelStatus', 'manualSignalsRunBadge', 'manualCapacityValue',
        'manualMarket', 'manualDay', 'manualTimezone', 'manualSignalText',
        'manualPreviewButton', 'manualPreviewResult', 'manualScheduleConfirm',
        'manualScheduleButton', 'manualPauseButton', 'manualCancelButton',
        'manualSignalsFeedback', 'manualQueueList',
    ):
        assert f'id="{control}"' in manual
    assert '#manual-dashboard .manual-workspace-grid{' in SOURCE
    assert '@media(max-width:760px)' in SOURCE
    assert 'Configure conta e proteções deste painel; prepare e agende listas manualmente.' not in manual
    assert 'Escolha o mercado, o dia e o fuso. Cada linha é validada separadamente.' not in manual


def test_menu_and_panels_are_explicit_and_do_not_offer_general_settings():
    nav = SOURCE.split('<nav id="primaryNavigation"', 1)[1].split("</nav>", 1)[0]
    assert 'data-view="dashboard"' in nav and '>Nexora Estratégias</button>' in nav
    assert 'data-view="manual-dashboard"' in nav and '>Nexora Manual</button>' in nav
    assert 'Configurar Robô</button>' not in nav
    assert '<section id="settings"' not in SOURCE
    assert '<section id="manual-dashboard"' in SOURCE
    assert "onclick=\"go('robot-config','manual')\"" in SOURCE
    assert "onclick=\"go('robot-config','strategies')\"" in SOURCE
    manual_start = SOURCE.split("async function loadManualSignalsState(){", 1)[1].split(
        "async function previewManualSignals()", 1
    )[0]
    assert "panel_mode=manual" in manual_start
    strategy_start = SOURCE.split("async function toggleRobot(){", 1)[1].split(
        "function money", 1
    )[0]
    assert "panel_mode=strategies" in strategy_start
