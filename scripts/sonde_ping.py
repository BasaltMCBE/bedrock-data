# Sonde temporaire : ping RakNet sur 127.0.0.1 et ::1 (port 19132)
import socket, struct
ping = b'\x01' + struct.pack('>q', 1) + bytes.fromhex('00ffff00fefefefefdfdfdfd12345678') + struct.pack('>q', 2)
for fam, host in ((socket.AF_INET, '127.0.0.1'), (socket.AF_INET6, '::1')):
    s = socket.socket(fam, socket.SOCK_DGRAM)
    s.settimeout(2)
    try:
        s.sendto(ping, (host, 19132))
        print(host, s.recvfrom(2048))
    except Exception as e:
        print(host, 'pas de réponse', e)
