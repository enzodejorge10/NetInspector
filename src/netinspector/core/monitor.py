import psutil, time

def traffic_sample(interface=None, previous=None, elapsed=None):
    counters=psutil.net_io_counters(pernic=True); now=time.monotonic()
    if interface and interface not in counters: raise ValueError("Interfaz no encontrada")
    selected={interface:counters[interface]} if interface else counters
    sent=sum(c.bytes_sent for c in selected.values()); recv=sum(c.bytes_recv for c in selected.values())
    up=down=0.0
    if previous:
        dt=elapsed or max(now-previous["time"], .001); up=max(0,sent-previous["sent"])/dt; down=max(0,recv-previous["recv"])/dt
    return {"time":now,"bytes_sent":sent,"bytes_recv":recv,"upload_bps":up,"download_bps":down}

def speed_mbps(bytes_per_second): return max(0.0,float(bytes_per_second))*8/1_000_000
