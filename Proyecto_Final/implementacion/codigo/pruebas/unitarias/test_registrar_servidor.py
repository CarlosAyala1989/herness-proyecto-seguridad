"""Controles del alta de hosts desde la terminal."""

import asyncssh
import pytest

from aplicacion.esquemas.inventario import CrearServidor
from aplicacion.interfaces.registro_servidores import interpretar_registro
from aplicacion.servicios.gestor_alta_servidores import guardar_host_verificado, obtener_clave_host


@pytest.fixture
def clave_host():
    return asyncssh.generate_private_key("ssh-ed25519").convert_to_public()


@pytest.fixture
def datos(clave_host):
    return CrearServidor(
        nombre="servidor-prueba",
        direccion="servidor.example",
        puerto_ssh=2222,
        usuario_conexion="operador",
        sistema_operativo="linux",
        referencia_credencial="archivo:prueba",
        huella_clave_host=clave_host.get_fingerprint(),
    )


@pytest.mark.parametrize("referencia", ["contrasena:secreto-de-prueba", "secreto-de-prueba"])
def test_el_alta_desde_chat_solo_acepta_referencias_ssh(referencia, datos):
    with pytest.raises(ValueError, match="Referencia SSH"):
        interpretar_registro(
            [
                datos.nombre,
                datos.direccion,
                str(datos.puerto_ssh),
                datos.usuario_conexion,
                datos.sistema_operativo,
                referencia,
                datos.huella_clave_host,
            ]
        )


def test_registra_host_en_puerto_no_estandar_sin_duplicarlo(tmp_path, datos, clave_host):
    ruta = tmp_path / "known_hosts"
    ruta.write_bytes(b"# inventario existente")
    ruta.chmod(0o600)
    guardar_host_verificado(ruta, datos, clave_host)
    guardar_host_verificado(ruta, datos, clave_host)
    assert ruta.read_bytes() == (
        b"# inventario existente\n[servidor.example]:2222 " + clave_host.export_public_key()
    )


def test_no_sustituye_una_clave_registrada(tmp_path, datos, clave_host):
    ruta = tmp_path / "known_hosts"
    anterior = asyncssh.generate_private_key("ssh-ed25519").export_public_key()
    contenido = b"[servidor.example]:2222 " + anterior
    ruta.write_bytes(contenido)
    ruta.chmod(0o600)
    with pytest.raises(ValueError, match="revocada o diferente"):
        guardar_host_verificado(ruta, datos, clave_host)
    assert ruta.read_bytes() == contenido


async def test_rechaza_huella_incorrecta_antes_de_autenticar(
    monkeypatch, datos, configuracion_pruebas
):
    async def negociar(host, puerto, *, server_host_key_algs, config):
        assert host == datos.direccion and puerto == datos.puerto_ssh and config is None
        assert server_host_key_algs
        return asyncssh.generate_private_key("ssh-ed25519").convert_to_public()

    monkeypatch.setattr(asyncssh, "get_server_host_key", negociar)
    with pytest.raises(ValueError, match="huella presentada"):
        await obtener_clave_host(datos, configuracion_pruebas)
