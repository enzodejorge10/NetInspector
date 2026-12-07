<div align="center">

# NetInspector

**Diagnóstico de red local, claro y bajo tu control.**

[![CI](https://github.com/enzodejorge10/NetInspector/actions/workflows/ci.yml/badge.svg)](https://github.com/enzodejorge10/NetInspector/actions/workflows/ci.yml)
[![Python 3.10+](https://img.shields.io/badge/python-3.10%2B-1677FF?logo=python&logoColor=white)](https://www.python.org/)
[![License: MIT](https://img.shields.io/badge/license-MIT-00B894.svg)](LICENSE)

</div>

NetInspector es una aplicación de escritorio y CLI para consultar interfaces, comprobar conectividad, analizar DNS, observar tráfico real y exportar informes. Funciona localmente y no cambia la configuración de red ni envía telemetría.

## Capturas

Las capturas muestran la aplicación en ejecución; los valores de red dependen del equipo.

<table>
  <tr>
    <td><img src="docs/screenshots/connectivity.png" alt="Pruebas de conectividad"><br><sub>Conectividad</sub></td>
    <td><img src="docs/screenshots/dns-analyzer.png" alt="Analizador DNS"><br><sub>Analizador DNS</sub></td>
  </tr>
  <tr>
    <td><img src="docs/screenshots/reports.png" alt="Exportación de informes"><br><sub>Informes</sub></td>
    <td><img src="docs/screenshots/settings.png" alt="Ajustes de NetInspector"><br><sub>Ajustes</sub></td>
  </tr>
</table>

## Funciones

- Interfaz oscura Qt con dashboard, interfaces, conectividad, DNS, gateway, monitor en vivo, diagnóstico, informes y ajustes.
- Datos de interfaces y tráfico obtenidos del sistema; ping con argumentos fijos y tiempo límite; consultas mediante dnspython.
- Preferencias e historial SQLite opcionales; exportación JSON, CSV y HTML con anonimización de IP y MAC.
- CLI para interfaces, ping, DNS, gateway e informe de diagnóstico.
- CI multiplataforma y creación de artefactos portables para Windows mediante GitHub Actions.

## Requisitos

Python 3.10 o superior (3.12 recomendado), Ubuntu/Linux o Windows 10/11 de 64 bits. Se requiere el ejecutable `ping` del sistema para las pruebas ICMP. La GUI usa PySide6.

## Linux

```bash
./setup.sh
./run.sh
./run-cli.sh --interfaces
```

Para crear una distribución Linux nativa:

```bash
./build_linux.sh
```

PyInstaller compila para el sistema operativo donde se ejecuta. No hacen falta privilegios de administrador para el uso normal.

## Windows

En Windows 10/11 x64, instala Python 3.12 y ejecuta `build_windows.bat` desde una terminal. Genera `dist/NetInspector.exe`, la carpeta portable y `NetInspector-Portable.zip`; si Inno Setup está instalado, también crea `dist/NetInspector-Setup.exe`.

Para compilar sin Windows local, abre **Actions → CI and Windows build** en GitHub y descarga el artefacto `NetInspector-Windows-…` cuando el workflow finalice correctamente. El workflow entrega los binarios como artefacto de CI; no publica una release. No se debe considerar validado el ejecutable hasta abrirlo y probar las funciones principales en Windows.

Para ejecutar desde el código fuente:

```powershell
py -3.12 -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install -e .
netinspector-gui
netinspector --interfaces
```

## CLI

```bash
netinspector --interfaces
netinspector --ping 1.1.1.1 --count 4
netinspector --dns example.com --type A
netinspector --dns 1.1.1.1 --type PTR
netinspector --gateway
netinspector --diagnostics --report report.json
```

La CLI imprime JSON. Los chequeos sin éxito y los errores de entrada devuelven un código distinto de cero.

## Privacidad y alcance

Los chequeos se ejecutan localmente. El diagnóstico consulta destinos públicos (incluidos `1.1.1.1` y `example.com`), que pueden estar bloqueados por la red; un fallo es un indicio, no una prueba concluyente. La comprobación de gateway puede depender de que el router responda en el puerto consultado. El sistema no expone de forma uniforme los servidores DNS ascendentes en todas las plataformas. Los informes se guardan únicamente en la ubicación elegida por el usuario.

## Desarrollo

```bash
python -m pip install -e '.[dev]'
python -m pytest -q
```

Consulta [SECURITY.md](SECURITY.md), [CONTRIBUTING.md](CONTRIBUTING.md) y [CHANGELOG.md](CHANGELOG.md). Licencia: [MIT](LICENSE).
