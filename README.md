# STELLARIS · Observatorio Virtual

Aplicación web educativa para planificar, validar y simular observaciones astronómicas antes de apuntar un telescopio. Desarrollada por el equipo **Discípulos de Richard Feynman** para el **Reto 11 del Hackathon Latinoamericano de Datos Abiertos — CoAfina 2026**.

* **Aplicación en línea:** [https://stellaris-coafina-2026.streamlit.app/](https://stellaris-coafina-2026.streamlit.app/)
* **Video de presentación (YouTube):** [Ver demostración de STELLARIS](https://youtu.be/XYnfcfVVpM8)
* **Alcance:** simulación formativa con modelos idealizados de montura y óptica; no envía comandos a hardware real ni sustituye protocolos mecánicos de seguridad.

---

## Funcionalidades principales

* **Configuración del observatorio (manual o en mapa interactivo):** definición de latitud, longitud, altitud y zona horaria IANA manualmente o haciendo clic sobre un mapa interactivo (`OpenStreetMap`, satélite y topográfico de `Esri`) con detección automática de zona horaria (`timezonefinder`) y elevación del terreno (`Open-Meteo`).
* **Motor astronómico y validación de restricciones:** conversión local → UTC, cálculo de Tiempo Sidéreo Local (LST), ángulo horario ($H$), altitud y azimut mediante **Astropy** (`HADec` / `AltAz`), verificando horizonte, límites instrumentales y el límite de ángulo horario del reto ($\vert{}H\vert{} \le 4\text{ h}$).
* **Montura y modelo óptico del telescopio:** soporte para modelado de montura altazimutal y ecuatorial junto con configuración óptica del instrumento (`mount.py` y `telescope.py`).
* **Simulación de trayectoria y seguimiento temporal:** visualización del recorrido desde la posición de reposo hasta el objetivo (controlando el cruce por $0^\circ / 360^\circ$ en azimut) y evaluación temporal minuto a minuto para detectar el primer instante de bloqueo.
* **Explorador de campo estelar (Gaia DR3):** consulta de fuentes reales de **Gaia DR3** en proyección gnomónica con vista **Científica** y vista **Ocular**, más conjuntos locales de respaldo para M42 y M45 en `data/`.
* **Alertas visuales y sonoras:** avisos inmediatos en pantalla acompañados de tono de alerta opcional (`audio.py`) ante parámetros inválidos o apuntamientos bloqueados.

---

## Estructura del repositorio

```text
stellaris/
├── .streamlit/
│   └── config.toml            # Tema y configuración visual de Streamlit
├── data/
│   ├── README.md              # Documentación de fuentes Gaia DR3, licencia y consulta ADQL
│   ├── m42_r1_g15.csv         # Catálogo de respaldo: Nebulosa de Orión (M42, r=1°, G≤15, 1402 fuentes)
│   └── m45_r1_g15.csv         # Catálogo de respaldo: Pléyades (M45, r=1°, G≤15, 1591 fuentes)
├── docs/
│   ├── README_Parte_A.md      # Documentación histórica del motor astronómico (Parte A)
│   └── casos_motor_A.csv      # Resultados numéricos de referencia del motor astronómico
├── tests/
│   ├── test_astro.py          # Pruebas de coordenadas, zonas horarias y validaciones
│   ├── test_audio.py          # Pruebas de generación de alertas sonoras
│   ├── test_motion.py         # Pruebas de trayectorias y seguimiento temporal
│   ├── test_mount.py          # Pruebas del modelo de monturas
│   └── test_telescope.py      # Pruebas del modelo óptico del telescopio
├── app.py                     # Interfaz principal en Streamlit
├── astro.py                   # Motor astronómico (ICRS → AltAz / HADec) y validaciones
├── audio.py                   # Generación de tono WAV de advertencia
├── catalog.py                 # Consulta y manejo del catálogo Gaia DR3
├── demo_astro.py              # Script de consola con casos de estudio desde Riobamba
├── map_picker.py              # Selector interactivo de mapa, zona IANA y elevación
├── motion.py                  # Trayectorias de apuntamiento y seguimiento temporal
├── mount.py                   # Cinemática y validación de monturas (altazimutal / ecuatorial)
├── plots.py                   # Gráficos interactivos con Plotly
├── telescope.py               # Parámetros y cálculos ópticos del telescopio
└── requirements.txt           # Dependencias para ejecución local y despliegue web
```

---

## Instalación y ejecución local

Requisitos: **Python 3.11+** y **Git**.

1. **Clonar el repositorio:**
   ```bash
   git clone [https://github.com/utdMauri/stellaris.git](https://github.com/utdMauri/stellaris.git)
   cd stellaris
   ```

2. **Crear y activar un entorno virtual:**
   * En **Windows (PowerShell)**:
```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
```
   * En **Linux / macOS**:
```bash
python3 -m venv .venv
source .venv/bin/activate
```

3. **Instalar las dependencias:**
   ```bash
   pip install -r requirements.txt
   ```

4. **Ejecutar la aplicación web:**
   ```bash
   streamlit run app.py
   ```
   La interfaz quedará disponible en `http://localhost:8501`.

### Ejecución del script de demostración en consola

Para reproducir los casos de estudio del motor astronómico (`astro.py`) desde la terminal o exportarlos a CSV:

```bash
python demo_astro.py
python demo_astro.py --guardar
```

---

## Fundamento astronómico y casos de referencia

### Transformaciones y restricciones

Las coordenadas ecuatoriales del objetivo $(\alpha, \delta)$ en el marco **ICRS** se transforman a coordenadas horizontales locales $(\mathrm{Alt}, \mathrm{Az})$ y al marco `HADec` mediante Astropy. El ángulo horario se expresa en un marco coherente con el Tiempo Sidéreo Local aparente ($\mathrm{LST}$) como:

$$H = \mathrm{LST} - \alpha$$

donde $H < 0$ indica que el objeto se encuentra al este del meridiano local y $H > 0$ al oeste. En geometría esférica idealizada, la altitud angular $h$ se relaciona con la latitud del observador $\varphi$, la declinación $\delta$ y el ángulo horario $H$ mediante:

$$\sin h = \sin\varphi\sin\delta + \cos\varphi\cos\delta\cos H$$

Un apuntamiento se considera válido únicamente si cumple sin redondeo:

* Horizonte geométrico: $\mathrm{Alt} \ge 0^\circ$
* Límites instrumentales configurados: $h_{\min} \le \mathrm{Alt} \le h_{\max}$
* Límite angular del reto: $\vert{}H\vert{} \le 4\text{ h}\;(\pm 60^\circ)$

El modelo considera objetivos celestes fijos (sin movimiento propio ni paralaje), horizonte plano y sin refracción atmosférica avanzada.

### Casos de estudio base (M45 desde Riobamba, Ecuador)

Tomando como referencia Riobamba ($\varphi = -1.67^\circ$, $\lambda = -78.65^\circ$, $2750\text{ m}$, `America/Guayaquil`), las Pléyades ($\mathrm{RA} = 56.75^\circ$, $\mathrm{Dec} = 24.12^\circ$), $h_{\max} = 85^\circ$ y $\vert{}H\vert{} \le 4\text{ h}$:

| Fecha y hora local | Altitud mínima | Altitud | Azimut | Ángulo horario ($H$) | Estado |
|---|---:|---:|---:|---:|---|
| 27/11/2026 21:00 | 10° | 44.300° | 53.017° | -2.5877 h | Permitido |
| 27/11/2026 14:00 | 10° | -48.632° | 54.017° | -9.6068 h | Bloqueado por horizonte y $H$ |
| 28/11/2026 04:00 | 10° | 20.609° | 296.692° | +4.4315 h | Bloqueado por $H$ |
| 27/11/2026 21:00 | 50° | 44.300° | 53.017° | -2.5877 h | Bloqueado por límite instrumental |

Los valores numéricos completos se encuentran archivados en `docs/casos_motor_A.csv`.

---

## Pruebas automatizadas

El repositorio incluye pruebas unitarias con `pytest` para validar el motor astronómico, las monturas, el modelo óptico, las trayectorias y el módulo de audio:

```bash
python -m pytest -q
```

Para comprobar los cálculos frente a un planetario externo (por ejemplo, [Stellarium](https://stellarium.org/)), utiliza exactamente la misma ubicación, instante UTC y sistema de referencia ICRS.

---

## Despliegue y flujo de colaboración

La aplicación está desplegada en **Streamlit Community Cloud** ([stellaris-coafina-2026.streamlit.app](https://stellaris-coafina-2026.streamlit.app/)) conectada directamente a la rama `main` (`app.py` como punto de entrada). Todo cambio fusionado en `main` actualiza automáticamente la versión web.

Para proponer mejoras o nuevas funcionalidades:

1. Actualiza tu rama `main` (`git switch main && git pull`).
2. Crea una rama descriptiva (`git switch -c feature/nombre-cambio`).
3. Verifica que `python -m pytest -q` pase en verde antes de hacer `push`.
4. Abre un Pull Request hacia `main`.

---

## Fuentes y créditos

* **Equipo:** Discípulos de Richard Feynman — CoAfina 2026 (Reto 11).
* **Motor astronómico:** [Astropy](https://docs.astropy.org/) (`HADec`, `AltAz`, `Time`, `astropy-iers-data`).
* **Catálogo estelar:** [Gaia DR3](https://gea.esac.esa.int/archive/) (ESA/Gaia/DPAC, licencia CC BY-NC 3.0 IGO) con respaldo vía CDS VizieR Mirror (CfA Harvard, `I/355/gaiadr3`). Detalles de descarga y consulta ADQL en [`data/README.md`](data/README.md).
* **Mapas y elevación:** [OpenStreetMap](https://www.openstreetmap.org/), [Esri World Imagery / Topo](https://www.esri.com/) y [Open-Meteo Elevation API](https://open-meteo.com/).