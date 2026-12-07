import json
from netinspector.core import network, dns, monitor, connectivity
from netinspector.utils.validators import parse_ip, validate_domain

def test_interfaces_are_detected():
    assert isinstance(network.get_interfaces(),list)

def test_ip_and_domain_validation():
    assert str(parse_ip('127.0.0.1'))=='127.0.0.1'
    assert validate_domain('Example.COM')=='example.com'
    for value in ('not a host','-bad.example','x'*260+'.com'):
        try: validate_domain(value)
        except ValueError: pass
        else: raise AssertionError(value)

def test_dns_validation_error():
    result=dns.query('bad host','A')
    assert result['error'] and result['answers']==[]

def test_speed_calculation():
    assert monitor.speed_mbps(125000)==1

def test_ping_statistics_with_mock(monkeypatch):
    class P:
        stdout='64 bytes time=10.2 ms\n64 bytes time=20 ms'
        stderr=''
        returncode=0
    monkeypatch.setattr(connectivity.subprocess,'run',lambda *a,**k:P())
    r=connectivity.ping('example.com',3)
    assert (r['sent'],r['received'],r['lost'])==(3,2,1)
    assert abs(r['loss_percent']-100/3)<1e-9
    assert r['min_ms']==10.2 and r['max_ms']==20

def test_report_formats(tmp_path):
    from netinspector.utils.exporters import export_report
    data={'interfaces':[{'ip':'192.168.1.4','mac':'aa:bb:cc:dd:ee:ff'}]}
    for ext in ('.json','.csv','.html'):
        p=export_report(data,tmp_path/('report'+ext),True); assert p.exists() and p.stat().st_size
    parsed=json.loads((tmp_path/'report.json').read_text()); assert parsed['interfaces'][0]['ip']=='192.168.x.x'

def test_settings_persist(tmp_path):
    from netinspector.storage.database import Store
    db=Store(tmp_path/'prefs.sqlite3'); db.set('interval',1500); db.add_history('ping',{'ok':True})
    db2=Store(tmp_path/'prefs.sqlite3'); assert db2.get('interval')==1500; assert db2.history()[0]['payload']=={'ok':True}

def test_dns_query_catches_resolver_error(monkeypatch):
    import dns.resolver as dnspython_resolver
    def nope(*a,**k): raise dnspython_resolver.NoAnswer
    monkeypatch.setattr(dnspython_resolver.Resolver,'resolve',nope)
    result=dns.query('example.com','A'); assert result['error'] and result['answers']==[]
