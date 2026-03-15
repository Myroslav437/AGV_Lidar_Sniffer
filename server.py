"""
UDP Server using scapy for promiscuous-mode packet capture.

Captures LiDAR UDP packets from the wire regardless of destination MAC address,
enabling passive sniffing from a test access point without interference.
"""
import threading
import queue
from scapy.all import sniff, UDP, IP, Raw, conf


class UDP_Server:
    def __init__(self, user_port=9090, user_ip='empty', max_data_lenght=1024, iface=None):
        """
        Args:
            user_port: UDP port to filter for.
            user_ip: Target IP to filter for (destination in packets).
            max_data_lenght: Not used in scapy mode, kept for API compatibility.
            iface: Network interface name for capture. Auto-detected if None.
        """
        self.port = user_port
        self.ip_number = user_ip
        self.max_data_len = max_data_lenght
        self.iface = iface
        self.received_data = []
        self.sender_adress = None

        self._packet_queue = queue.Queue(maxsize=5000)
        self._sniffer_thread = None
        self._running = False

    def _find_interface(self):
        """Find the network interface to capture on.

        Matches by IP address first, then by description keywords.
        Uses conf.ifaces for friendly names instead of opaque GUIDs.
        """
        # Try matching by IP address (most reliable)
        if self.ip_number and self.ip_number != 'empty':
            for name, iface_obj in conf.ifaces.items():
                ip = getattr(iface_obj, 'ip', '')
                if ip == self.ip_number:
                    friendly = getattr(iface_obj, 'name', name)
                    desc = getattr(iface_obj, 'description', '')
                    print(f"Auto-detected interface by IP ({ip}): "
                          f"{friendly} ({desc})", flush=True)
                    return friendly

        # Fallback: match by description keywords
        for name, iface_obj in conf.ifaces.items():
            desc = str(getattr(iface_obj, 'description', '')).lower()
            friendly = getattr(iface_obj, 'name', str(name))
            if any(kw in desc for kw in ['ethernet', 'asix', 'usb to']):
                print(f"Auto-detected interface by description: "
                      f"{friendly} ({desc})", flush=True)
                return friendly

        # Last resort: list all and use first non-loopback
        print("Could not auto-detect interface. Available:", flush=True)
        first = None
        for name, iface_obj in conf.ifaces.items():
            friendly = getattr(iface_obj, 'name', str(name))
            desc = getattr(iface_obj, 'description', '?')
            ip = getattr(iface_obj, 'ip', '')
            print(f"  {friendly}: {desc} (IP: {ip})", flush=True)
            if first is None and 'loopback' not in str(desc).lower():
                first = friendly
        return first

    def _packet_handler(self, pkt):
        """Callback for each captured packet."""
        if UDP in pkt and Raw in pkt:
            udp = pkt[UDP]
            if udp.dport == self.port:
                payload = bytes(pkt[Raw].load)
                sender = (pkt[IP].src, udp.sport) if IP in pkt else (None, None)
                self._packet_queue.put((payload, sender))

    def _sniffer_loop(self):
        """Run scapy sniffer in a background thread."""
        bpf_filter = f"udp port {self.port}"
        try:
            sniff(
                iface=self.iface,
                filter=bpf_filter,
                prn=self._packet_handler,
                store=False,
                stop_filter=lambda _: not self._running,
            )
        except Exception as e:
            print(f"Sniffer error: {e}", flush=True)

    def server_start(self):
        """Start the packet capture."""
        if self.iface is None:
            self.iface = self._find_interface()

        print(f"Starting promiscuous capture on: {self.iface}, port: {self.port}",
              flush=True)

        self._running = True
        self._sniffer_thread = threading.Thread(
            target=self._sniffer_loop,
            daemon=True,
            name="Scapy-Sniffer",
        )
        self._sniffer_thread.start()
        print("Sniffer running (promiscuous mode)", flush=True)

    def get_UDP_data(self):
        """Get the next captured UDP packet (blocks until available)."""
        payload, sender = self._packet_queue.get()
        self.received_data = payload
        self.sender_adress = sender

    def close_connection(self):
        """Stop the sniffer."""
        self._running = False
        if self._sniffer_thread is not None:
            self._sniffer_thread.join(timeout=3)
        print("Sniffer stopped", flush=True)