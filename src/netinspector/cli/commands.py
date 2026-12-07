import argparse, json, sys
from netinspector.core.network import get_interfaces, get_default_gateway
from netinspector.core.connectivity import ping
from netinspector.core.dns import query
from netinspector.core.diagnostics import run_diagnostics
from netinspector.utils.exporters import export_report

def main(argv=None):
    p=argparse.ArgumentParser(prog="netinspector",description="Diagnóstico de red local")
    g=p.add_mutually_exclusive_group(required=True); g.add_argument("--interfaces",action="store_true"); g.add_argument("--ping",metavar="HOST"); g.add_argument("--dns",metavar="DOMAIN"); g.add_argument("--gateway",action="store_true"); g.add_argument("--diagnostics",action="store_true")
    p.add_argument("--type",default="A",choices=["A","AAAA","MX","NS","TXT","CNAME","PTR"]); p.add_argument("--count",type=int,default=4); p.add_argument("--report",metavar="FILE")
    a=p.parse_args(argv)
    try:
        if a.interfaces: data=get_interfaces()
        elif a.ping: data=ping(a.ping,a.count)
        elif a.dns: data=query(a.dns,a.type)
        elif a.gateway: data=get_default_gateway()
        else: data=run_diagnostics()
        print(json.dumps(data,indent=2,ensure_ascii=False,default=str))
        if a.report: export_report(data,a.report)
        if isinstance(data,dict) and (data.get("error") or data.get("success") is False): return 2
        return 0
    except (ValueError,RuntimeError,OSError) as exc:
        print(f"Error: {exc}",file=sys.stderr); return 2
if __name__=="__main__": raise SystemExit(main())
