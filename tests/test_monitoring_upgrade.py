from datetime import date
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from app import monitoring
from app.models import Base, Claim, Item, Location, User


def test_business_threshold():
    m = monitoring.Monitor()
    assert not m.evaluate(pending_claims=9)
    rule, level, message = m.evaluate(pending_claims=10)[0]
    assert rule == 'pending_claims' and level == 'WARNING'
    assert 'Value: 10' in message and 'Threshold: >= 10' in message
    assert not m.evaluate(pending_claims=None)
    assert {r[0] for r in m.evaluate(db_ok=False, pending_claims=10)} == {'database'}


def test_system_and_ai_rules():
    m = monitoring.Monitor()
    for _ in range(5):
        m.record_request('GET', '/test', 500, 6)
        m.record_ai_call(False, 503)
    rules = {r[0]: r[2] for r in m.evaluate()}
    assert set(rules) == {'server_errors', 'ai_failures', 'slow'}
    assert all('Metric:' in msg and 'Value:' in msg and 'Threshold:' in msg for msg in rules.values())


def test_pending_count_and_check(monkeypatch):
    engine = create_engine('sqlite:///:memory:')
    Base.metadata.create_all(engine)
    sessions = sessionmaker(bind=engine)
    monkeypatch.setattr(monitoring.db, 'SessionLocal', sessions)
    monkeypatch.setattr(monitoring.db, 'ping', lambda: True)
    with sessions() as s:
        s.add_all([User(id=1,email='finder@example.test',name='Finder',password_hash='test'), User(id=2,email='claimant@example.test',name='Claimant',password_hash='test'), Location(id=1,name='Library')])
        s.flush()
        for i in range(1, 13):
            s.add(Item(id=i,type='found',title='Test item',category='other',location_id=1,date=date.today(),owner_id=1))
        s.flush()
        for i in range(1, 13):
            s.add(Claim(item_id=i,claimant_id=2,message='Test',status='pending' if i<=10 else 'rejected'))
        s.commit()
    assert monitoring._count_pending_claims() == 10
    m = monitoring.Monitor()
    captured = []
    monkeypatch.setattr(m, 'fire', lambda *args: captured.append(args) or True)
    assert m.check() == ['pending_claims']
    assert captured[0][0] == 'pending_claims'
    assert m.snapshot()['business']['pendingClaims'] == 10
    with sessions() as s:
        s.query(Claim).filter(Claim.item_id == 1).one().status = 'approved'
        s.commit()
    assert m.check() == []
    assert m.snapshot()['business']['pendingClaims'] == 9
    engine.dispose()
