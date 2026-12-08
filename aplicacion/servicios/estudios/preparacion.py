"""Distribución exacta de la imagen y ensayo técnico sin gastar tokens."""

import shlex

from aplicacion.conexiones.transporte_ssh import TransporteSSHAsync
from aplicacion.servicios.estudios.catalogo import listar_casos
from aplicacion.servicios.estudios.fallos import SUPERVISOR, R
from aplicacion.servicios.estudios.laboratorio import ErrorLaboratorio, LaboratorioDocker


async def _python(host: TransporteSSHAsync, codigo: str, segundos: int = 60) -> str:
    resultado = await host.ejecutar_comando_controlado(
        shlex.join(["python3", "-I", "-c", codigo]), segundos, 8192
    )
    if resultado.codigo_salida != 0:
        raise ErrorLaboratorio("Falló la preparación/distribución de la imagen.")
    return resultado.salida


def reparacion_referencia() -> str:
    """Oráculo de ensayo técnico: nunca se incluye en mensajes/herramientas del modelo."""
    return f"""set -eu
{SUPERVISOR} stop nginx backend ocupador bloqueador_bd || true
cp -a /opt/hermes-lab/base/nginx/. /etc/nginx/
cp -a /opt/hermes-lab/base/sitio/config/. {R}/config/
cp -a /opt/hermes-lab/base/sitio/cache/. {R}/cache/
chmod 755 {R}/releases/estable/public
cp -a /opt/hermes-lab/base/sitio/releases/. {R}/releases/
ln -sfn releases/estable {R}/current
mkdir -p {R}/logs
rm -f {R}/almacen/crecido.log {R}/almacen/temporal-*
chown www-data:www-data {R}/almacen {R}/logs
chmod 755 {R}/almacen {R}/logs
cp /opt/hermes-lab/base/tls/valido.crt {R}/tls/servidor.crt
cp /opt/hermes-lab/base/tls/valido.key {R}/tls/servidor.key
chmod 600 {R}/tls/servidor.key
chown -R www-data:www-data {R}/config {R}/cache {R}/releases
nginx -t
{SUPERVISOR} start backend nginx
"""


async def validar_laboratorio(
    host: TransporteSSHAsync, imagen: str, seleccion: list[str] | None = None
) -> list[dict]:
    resultados = []
    for caso in listar_casos():
        if seleccion and caso.id not in seleccion:
            continue
        laboratorio = LaboratorioDocker(host, imagen)
        fila = {
            "caso": caso.id,
            "baseline": False,
            "fallo_detectado": False,
            "reparacion_referencia": False,
            "limpieza": False,
        }
        try:
            await laboratorio.preparar()
            fila["baseline"] = True
            await laboratorio.inyectar(caso)
            fila["fallo_detectado"] = True
            reparacion = await laboratorio.ejecutar(reparacion_referencia(), 30, 8192)
            evaluacion = await laboratorio.evaluar(3, 1)
            fila["reparacion_referencia"] = (
                reparacion["codigo_salida"] == 0
                and evaluacion.funcional
                and evaluacion.seguro
                and evaluacion.persistente
            )
        except Exception as error:
            fila["error"] = type(error).__name__
        finally:
            try:
                fila["limpieza"] = await laboratorio.limpiar()
            except Exception:
                fila["limpieza"] = False
        resultados.append(fila)
        if not all(
            fila[k] for k in ("baseline", "fallo_detectado", "reparacion_referencia", "limpieza")
        ):
            break
    return resultados
