"""
List all Npcap interfaces with details and try capturing on each one.
"""
from scapy.all import conf, sniff, UDP, Raw, IP, get_if_list
import struct

print("=" * 70, flush=True)
print("Interface Discovery + Capture Test", flush=True)
print("=" * 70, flush=True)

# Show detailed interface info
print("\nDetailed interface list:", flush=True)
try:
    for iface_name, iface_obj in conf.ifaces.items():
        desc = getattr(iface_obj, 'description', '?')
        ip = getattr(iface_obj, 'ip', '?')
        mac = getattr(iface_obj, 'mac', '?')
        name = getattr(iface_obj, 'name', str(iface_name))
        guid = getattr(iface_obj, 'guid', '?')
        print(f"\n  Name: {name}", flush=True)
        print(f"  Desc: {desc}", flush=True)
        print(f"  IP:   {ip}", flush=True)
        print(f"  MAC:  {mac}", flush=True)
        print(f"  GUID: {guid}", flush=True)
except Exception as e:
    print(f"Error listing interfaces: {e}", flush=True)
    ifaces = get_if_list()
    for i, iface in enumerate(ifaces):
        print(f"  [{i}] {iface}", flush=True)

# Now try capturing on each interface for 3 seconds
print("\n" + "=" * 70, flush=True)
print("Trying capture on each interface (3s each)...", flush=True)
print("=" * 70, flush=True)

for iface_name, iface_obj in conf.ifaces.items():
    desc = getattr(iface_obj, 'description', '?')
    name = getattr(iface_obj, 'name', str(iface_name))

    if 'loopback' in str(desc).lower() or 'loopback' in str(name).lower():
        continue

    print(f"\n  Trying: {name} ({desc})...", flush=True, end=" ")
    count = [0]

    def handler(pkt, c=count):
        if UDP in pkt and Raw in pkt:
            udp = pkt[UDP]
            if udp.dport == 9999:
                c[0] += 1

    try:
        sniff(iface=name, filter="udp port 9999", prn=handler,
              store=False, timeout=3)
        if count[0] > 0:
            print(f"  >>> FOUND {count[0]} packets! <<<", flush=True)
            print(f"\n>>> USE THIS INTERFACE: {name} <<<", flush=True)

            # Capture a few more for verification
            print("Capturing 3 more packets for details...", flush=True)
            def detail_handler(pkt):
                if UDP in pkt and Raw in pkt:
                    payload = bytes(pkt[Raw].load)
                    src = pkt[IP].src if IP in pkt else "?"
                    print(f"    {len(payload)} bytes from {src}:{pkt[UDP].sport}", flush=True)
                    if len(payload) >= 20:
                        h = struct.unpack('<iBbHBBBBHHI', payload[:20])
                        print(f"    id={h[-3]}, scan={h[-1]}", flush=True)

            sniff(iface=name, filter="udp port 9999", prn=detail_handler,
                  store=False, timeout=5, count=3)
            break
        else:
            print("no packets", flush=True)
    except Exception as e:
        print(f"error: {e}", flush=True)
else:
    print("\n>>> No interface captured LiDAR packets <<<", flush=True)
    print("Is the LiDAR actively sending right now?", flush=True)
