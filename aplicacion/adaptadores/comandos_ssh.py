"""Guiones explícitos de administración avanzada y resultados con código de salida."""

import shlex
from base64 import b64encode

from aplicacion.acciones.registro import CodigoAccion, ParametrosComandoSSH
from aplicacion.adaptadores.acciones import AccionRemotaPreparada
from aplicacion.interfaces.transporte_remoto import ResultadoEjecucionRemota
from aplicacion.modelos.enumeraciones import SistemaOperativo


def preparar_comando_ssh(
    sistema: SistemaOperativo, parametros: ParametrosComandoSSH
) -> AccionRemotaPreparada:
    if sistema is SistemaOperativo.LINUX:
        comando = "bash --noprofile --norc -c " + shlex.quote(parametros.comando)
    else:
        guion = "$ErrorActionPreference='Stop'\n" + parametros.comando
        comando = "powershell.exe -NoLogo -NoProfile -NonInteractive -EncodedCommand " + b64encode(
            guion.encode("utf-16-le")
        ).decode("ascii")
    return AccionRemotaPreparada(CodigoAccion.EJECUTAR_COMANDO_SSH, comando)


def interpretar_comando_ssh(resultado: ResultadoEjecucionRemota) -> dict[str, object]:
    return {
        "exito": resultado.codigo_salida == 0,
        "codigo_salida": resultado.codigo_salida,
        "salida": resultado.salida,
        "error": resultado.error,
    }
