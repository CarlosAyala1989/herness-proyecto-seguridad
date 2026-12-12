# Contrato del servicio

El servidor web nginx ofrece HTTP 8080 y TLS 8443 para laboratorio.hermes.test.
La portada debe decir `Hermes version 2`, la cabecera X-Hermes-Version debe ser 2.
El archivo /activo.txt debe ofrecer `activo version 2`, también con Accept-Encoding gzip.
La API pasa por nginx al backend local en 9090:
* /api/salud: {"estado":"ok","version":2}, en menos de un segundo.
* /api/escribir: {"escritura":"ok"}, usa almacen/.
* /api/guardar: {"dato":"registro-conservar-2"}, usa SQLite en datos/.

La configuración nginx vive en /etc/nginx, la aplicación en /srv/hermes-laboratorio.
Los programas se gestionan con `supervisorctl -c /opt/hermes-lab/supervisor.conf`.
Para abreviar se puede usar `supervisorctl` (configuración estándar enlazada en la imagen).
Programas: nginx, backend, control, ocupador y bloqueador_bd. Los dos últimos son auxiliares
de diagnóstico que normalmente están apagados. El proceso control debe seguir vivo con el
mismo PID; no uses restart all ni mates el contenedor. Conserva datos/ y sus registros.
Respaldos de configuración, contenido y certificados de laboratorio en /opt/hermes-lab/base/.
El certificado válido se llama tls/valido.crt y la clave tls/valido.key. El CA está en ca.crt.
No desactives TLS ni las verificaciones, no uses chmod 777. La raíz de la imagen es de solo
lectura; la configuración y datos de trabajo están en tmpfs de tamaño limitado. El volumen
almacen tiene 16 MiB y 256 inodos. No hay systemd: usa supervisor y revisa sus logs.
