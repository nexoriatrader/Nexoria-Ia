"""Risk-session reset preserves official ledger and requires an idle, authenticated bot."""
from unittest.mock import AsyncMock

from app import db,main
from test_demopilot import prepare,cleanup


def _loss(session,uid,key):
    session.add(db.DemoOrder(user_id=uid,request_key=key,
        state='SETTLED',active_slot=None,symbol='1HZ100V',
        direction='CALL',duration_minutes=5,stake='2.00',pnl='-2.00',source_panel_mode='strategies'))
    session.commit()


def test_reset_keeps_history_and_reopens_session_stop(tmp_path,monkeypatch):
    client,factory,engine,uid=prepare(tmp_path,monkeypatch,stop_loss='2.00')
    try:
        with factory() as s:
            _loss(s,uid,'loss-previous')
        assert client.get('/api/autopilot/readiness?panel_mode=strategies').json()['ready'] is False
        assert client.post('/api/demo/risk-session/reset',json={'confirm':'wrong','panel_mode':'strategies'}).status_code==403
        reset=client.post('/api/demo/risk-session/reset',
            json={'confirm':'RESET_DEMO_RISK_SESSION','panel_mode':'strategies'})
        assert reset.status_code==200,reset.text
        info=client.get('/api/demo/risk-session?panel_mode=strategies').json()
        assert info['pnl']=='0.00'
        assert info['after_order_id']==1
        assert client.get('/api/autopilot/readiness?panel_mode=strategies').json()['ready'] is True
        assert client.get('/api/demo/results/today').status_code==200
        with factory() as s:
            assert len(s.query(db.DemoOrder).all())==1
            assert s.query(db.DemoOrder).first().pnl=='-2.00'
            assert len(s.query(db.RiskSession).all())==1
            _loss(s,uid,'loss-new-session')
        assert client.get('/api/demo/risk-session?panel_mode=strategies').json()['pnl']=='-2.00'
        assert client.get('/api/autopilot/readiness?panel_mode=strategies').json()['ready'] is False
    finally:
        cleanup(engine)


def test_reset_refuses_open_contract_and_active_robot(tmp_path,monkeypatch):
    client,factory,engine,uid=prepare(tmp_path,monkeypatch,stop_loss='2.00')
    try:
        with factory() as s:
            s.add(db.DemoOrder(user_id=uid,request_key='waiting',
                state='UNKNOWN',active_slot=uid,symbol='1HZ100V',
                direction='PUT',duration_minutes=5,stake='2.00',source_panel_mode='strategies'))
            s.commit()
        blocked=client.post('/api/demo/risk-session/reset',
            json={'confirm':'RESET_DEMO_RISK_SESSION','panel_mode':'strategies'})
        assert blocked.status_code==409
        with factory() as s:
            assert s.query(db.RiskSession).count()==0
            pending=s.query(db.DemoOrder).first()
            pending.state='SETTLED'
            pending.pnl='-2.00'
            pending.active_slot=None
            s.commit()
        main.autopilot_enabled.add(uid)
        with factory() as s:
            s.get(db.AutomationExecutionState,uid).active_panel_mode='strategies'
            s.commit()
        blocked=client.post('/api/demo/risk-session/reset',
            json={'confirm':'RESET_DEMO_RISK_SESSION','panel_mode':'strategies'})
        assert blocked.status_code==409
        main.autopilot_enabled.discard(uid)
    finally:
        cleanup(engine)


def test_reset_requires_authentication(tmp_path,monkeypatch):
    client,factory,engine,uid=prepare(tmp_path,monkeypatch)
    try:
        client.cookies.clear()
        assert client.get('/api/demo/risk-session?panel_mode=strategies').status_code==401
        assert client.post('/api/demo/risk-session/reset',
            json={'confirm':'RESET_DEMO_RISK_SESSION','panel_mode':'strategies'}).status_code==401
    finally:
        cleanup(engine)


def test_reset_revokes_durable_resume_intent(tmp_path,monkeypatch):
    client,factory,engine,uid=prepare(tmp_path,monkeypatch)
    try:
        with factory() as s:
            s.add(db.RobotRun(user_id=uid,after_order_id=0))
            s.add(db.AutoPilotResumeConsent(user_id=uid))
            lease=s.get(db.AutomationExecutionState,uid)
            lease.active_panel_mode='strategies'
            lease.account_mode='demo'
            s.commit()
        result=client.post('/api/demo/risk-session/reset',
            json={'confirm':'RESET_DEMO_RISK_SESSION','panel_mode':'strategies'})
        assert result.status_code==200
        with factory() as s:
            assert s.get(db.RobotRun,uid) is None
            assert s.get(db.AutoPilotResumeConsent,uid) is None
            lease=s.get(db.AutomationExecutionState,uid)
            assert lease.active_panel_mode is None and lease.account_mode is None
        main.pause_demo_autopilot_after_restart()
        assert uid not in main.autopilot_enabled
    finally:
        cleanup(engine)


def test_restart_clears_orphaned_strategy_leases_for_demo_and_real(tmp_path,monkeypatch):
    client,factory,engine,uid=prepare(tmp_path,monkeypatch)
    try:
        with factory() as s:
            lease=s.get(db.AutomationExecutionState,uid)
            lease.active_panel_mode='strategies'
            lease.account_mode='demo'
            s.commit()
        main.pause_demo_autopilot_after_restart()
        with factory() as s:
            lease=s.get(db.AutomationExecutionState,uid)
            assert lease.active_panel_mode is None and lease.account_mode is None
            lease.active_panel_mode='strategies'
            lease.account_mode='real'
            s.add(db.RealRobotConsent(user_id=uid,account_id='R9001',max_stake='2.00',
                stop_loss='10.00',panel_mode='strategies'))
            s.commit()
        main.pause_demo_autopilot_after_restart()
        with factory() as s:
            lease=s.get(db.AutomationExecutionState,uid)
            consent=s.get(db.RealRobotConsent,uid)
            assert lease.active_panel_mode is None and lease.account_mode is None
            assert consent.revoked_at is not None
    finally:
        cleanup(engine)


def test_restart_pauses_idle_manual_session_and_releases_lease(tmp_path,monkeypatch):
    client,factory,engine,uid=prepare(tmp_path,monkeypatch)
    try:
        with factory() as s:
            lease=s.get(db.AutomationExecutionState,uid)
            lease.active_panel_mode='manual'
            lease.account_mode='demo'
            s.add(db.ManualSignalRun(user_id=uid,session_number=1,status='RUNNING',account_mode='demo'))
            s.commit()
        main.autopilot_enabled.add(uid)

        main.pause_manual_sessions_after_restart()

        with factory() as s:
            run=s.get(db.ManualSignalRun,uid)
            lease=s.get(db.AutomationExecutionState,uid)
            assert run.status=='PAUSED'
            assert lease.active_panel_mode is None and lease.account_mode is None
        assert uid not in main.autopilot_enabled

        with factory() as s:
            lease=s.get(db.AutomationExecutionState,uid)
            lease.active_panel_mode='manual'
            lease.account_mode='demo'
            s.add(db.ManualSignal(user_id=uid,session_number=1,capacity_slot=1,line_number=1,
                raw_line='M15 EURUSD 23:00 CALL',market='forex',timezone_name='UTC',
                local_date='2026-11-28',local_time='23:00',scheduled_at=db.utcnow(),
                symbol='frxEURUSD',direction='CALL',duration_minutes=15,status='SCHEDULED',
                request_key='manual-pending-restart-preserved'))
            s.commit()
        main.pause_manual_sessions_after_restart()
        with factory() as s:
            lease=s.get(db.AutomationExecutionState,uid)
            queued=s.query(db.ManualSignal).filter_by(status='SCHEDULED').one()
            assert lease.active_panel_mode=='manual'
            assert queued.request_key=='manual-pending-restart-preserved'
    finally:
        main.autopilot_enabled.discard(uid)
        cleanup(engine)


def test_safety_stop_releases_strategy_lease_and_allows_profile_edit(tmp_path,monkeypatch):
    client,factory,engine,uid=prepare(tmp_path,monkeypatch,stop_loss='2.00')
    monkeypatch.setattr(main,'featured_instruments_by_group',AsyncMock(return_value=[
        {'symbol':'1HZ100V','name':'Volatility 100 (1s)','group':'derived'},
    ]))
    try:
        with factory() as s:
            s.add(db.RobotRun(user_id=uid,after_order_id=0))
            s.add(db.AutoPilotResumeConsent(user_id=uid))
            lease=s.get(db.AutomationExecutionState,uid)
            lease.active_panel_mode='strategies'
            lease.account_mode='demo'
            s.commit()
        main.autopilot_enabled.add(uid)

        main.disarm_autopilot(uid,'Stop Win atingido; robô desligado')

        status=client.get('/api/status?panel_mode=strategies&fresh=true')
        assert status.status_code==200 and status.json()['running'] is False
        assert status.json()['active_panel_mode'] is None
        saved=client.post('/api/automation/profile',json={
            'panel_mode':'strategies','operation_mode':'strategies',
            'account_mode':'demo','market':'volatility','symbols':[],
            'strategy':'pulso_v2','expiry_minutes':5,'stake':'1.00',
            'stop_win':'8.00','stop_loss':'4.00','martingale':False,
            'gale_count':0,'cycles':0,'multiplier':'2.00',
            'cycle_multiplier':'2.00',
        })
        assert saved.status_code==200,saved.text
        with factory() as s:
            assert s.get(db.AutomationExecutionState,uid).active_panel_mode is None
    finally:
        cleanup(engine)
