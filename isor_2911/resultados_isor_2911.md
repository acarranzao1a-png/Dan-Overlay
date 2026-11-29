# Evaluación Comparativa ISOR 3.3.1 — `isor_2911`

Fecha de corte: `2026-11-29` | Versión del modelo: `isor-rice-e4-moe-phys96` (`schema: e4_v1`, DanOverlay `3.3.1`) | Cobertura benchmark: **1,280 / 1,280 mapas rice (100.0 %)** (+ 102 mapas LN base de `ISOR.csv`, 1,382 filas en [`isor_2911.csv`](./isor_2911.csv))

---

## 1. Mejoras del algoritmo hasta ahora

Desde DanOverlay `3.3` ([`ISOR.csv`](../src/08_isor_engine/ISOR.csv)) pasando por la fase intermedia `E3` ([`isor_2611.csv`](../isor_2611/isor_2611.csv)) hasta la versión **3.3.1 (Fase E4, `E4_T3_MoE_clean`)**, las actualizaciones se centraron exclusivamente en el motor de estimación Rice 4K sin modificar la interfaz, las skins ni el soporte LN base:

- **Reducción de error en `n = 1,106` (subconjunto común con `Koishi`):** el MAE bajó de **`0.1741`** (`3.3`, `71.79 %` en `<= 0.20`) a **`0.1657`** (`E3`, `72.97 %`) y finalmente a **`0.1617`** en `3.3.1` (**73.42 %** en valores redondeados a 2 decimales como CSV de producción; `72.42 %` sin redondear en validación OOF). Esto representa una reducción de MAE del **`7.12 %`** respecto a `3.3` CSV (y **`7.54 %`** frente a `ISOR B0` `3.3` bajo partición `Song-Group`, `0.1749`) y del **`2.41 %`** respecto a `E3`.
- **Recorte de colas de error:** la fracción de errores graves `abs(err) > 0.50` sobre `n = 1,106` cayó un **`30.19 %`** relativo, pasando de `4.79 %` (`3.3`) y `4.43 %` (`E3`) a **`3.35 %`** en `3.3.1` (y `0.45 %` para `abs(err) > 1.00`).
- **Generalización fuera de muestra y escala completa:** en `1,280` mapas rice completos, el MAE descendió de `0.2047` (`3.3`) a **`0.1950`** (`-4.73 %`); en los `616` mapas `OOS616` nunca vistos por la calibración Ridge histórica, el MAE bajó de `0.1340` a **`0.1226`** (`-8.54 %`, **`83.60 %`** dentro de `<= 0.20`); en los `152` packs oficiales (`1st -> Kappa`), la exactitud exacta subió de `120/152` (`MAE 0.3341`) a **`125/152` (`MAE 0.3049`)** en CV OOF (**`126/152`, `MAE 0.3060`** en el modelo final exportado).
- **Balance de comparativas:** en `n = 1,101` común entre los 5 algoritmos evaluados, `ISOR 3.3.1` obtiene la **mayor exactitud `<= 0.20` (`73.57 %`)** y el **menor P50 (`0.1200`)**; frente a `Mixed`, `XDC1` y `Roxy`, `ISOR 3.3.1` supera en MAE, `<= 0.20` y cara a cara (`55.67 %`, `52.23 %` y `61.84 %`), mientras que frente a `Koishi` (`n = 1,106`) el MAE global aún queda `+0.0077 DP` arriba (`0.1617` vs `0.1540`, cara a cara `549–557`, `49.64 %`) debido a la brecha en `OLD 486` (`0.2077` vs `0.1422`), compensada parcialmente en `NEW 620` (`0.1257` vs `0.1632`).

---

## 2. Cómo lo hemos mejorado

Todas las iteraciones desde `3.3` hasta `3.3.1` se validaron con **validación cruzada anidada por grupo de canción (`5×4 Song-Group CV`)**, evitando que versiones aceleradas (`x1.1`, `x1.2`, etc.) de una misma canción compartan entrenamiento y prueba, y verificando ausencia de fugas en selección de características y normalizadores.

### 2.1 Alineación de contrato, invariancia de espejo y monotonicidad (`E0 → E2`)
- **Unificación de escala y compuerta suave `C¹`:** la base lineal física alineada con el contrato de `3.3` (`dp_v33 - 0.5`) dejó atrás el salto discreto en `12.0` y `15.0` de `3.3` mediante una ventana cúbica suave de Hermite (`[8.5, 10.0, 16.5, 18.0]` en `3.3.1`) que combina gradualmente el modelo principal con la extrapolación física periférica.
- **Invariancia estricta bajo espejo (`D → N` / `S → J`):** las características simétricas de mano (`140 hand_sym_names`) y estadísticas psicométricas usan agregaciones ordenadas por par (`max/min`, promedio de manos y fracciones simétricas). En la verificación sobre el artefacto promovido (`10` mapas `.osu`), la deriva en `e4_psych`, `slices` y `phys96` fue `0.0e+00`, con variación máxima de extremo a extremo `<= 0.01 DP` por redondeo de `MSD/SR`.
- **Monotonicidad por rate:** verificada sobre `20` mapas escalados en `15` rates cada uno (`280` pasos cruzando los umbrales de transición `12.5` y `15.5` DP), obteniendo `0 / 280` inversiones pre y post sujeción (`max drop = 0.00 DP`) y mejorando la pendiente promedio en `420` pares reales de rates a `SlopeMAE = 0.2357` (ratio `0.945`).

### 2.2 Expansión temporal, psicométrica y de regímenes (`E3 → E4`)
- **Bloque temporal `E3` (`65 e3_temporal_names`):** trayectoria de carga ventana a ventana, relación pico/meseta, concentración temporal de densidad (Gini/entropía), aceleración de ráfagas y estadísticas `msd_full`.
- **Bloque psicométrico `E4` (`20 e4_psych_names`):** en lugar de usar solo métricas de pico, `extract_e4_psychometric_features` integra filtros exponenciales de fatiga exactos mediante multiplicación de Toeplitz en 2 niveles (`_exp_decay_grid_np`) y resuelve de forma vectorizada raíces cuadráticas del esfuerzo al `96 %` de clear por mano, jack, trill, esfuerzo global y esfuerzo conjunto (`e4_log_hand_eff_96`, `e4_log_joint_96`, `e4_fatigue_lift_96`, `e4_hand_balance_96`, además de fracciones micro-temporales `e4_true_sjack_frac`, `e4_chord_jack_frac`, `e4_ovlp_trans_frac`, `e4_clean_alt_frac`).
- **Estadísticas de rebanadas alineadas al SR (`34 sr_stat_names`):** cuantiles de ocupación y densidad por ventana activa/densa/dispersa y razones de régimen (`10–13.5` y `13.5+`).

### 2.3 Arquitectura MoE adaptativa por banda `C¹` y modelo físico `ISOR-Phys96` (`3.3.1`)
`E4_T3_MoE_clean` (`config/rice_model.json`, `2.29 MB`) reemplaza la mezcla plana de `2` miembros (`E3`) por un **Mixture-of-Experts suave de 5 expertos ortogonales** gobernado por una compuerta interna `C¹` en `[12.6, 13.4, 15.0, 15.8]` y una ventana externa `[8.5, 10.0, 16.5, 18.0]`:

- **Expertos de árboles en nivel:** `G_Hub45` (GBDT pérdida Huber con `45` variables curadas) y `G_L1` (GBDT pérdida `L1`) predicen directamente el nivel en banda media para estabilizar no linealidades y atípicos.
- **Expertos de núcleo en residuo:** `S32_top65` (SVR RBF sobre residuo con Top-`65` por correlación) y `RK32_tARD` (Ridge Kernel Matern-`3/2` con escalamiento `ARD` temporal y transformación `signed_log1p` + estandarización) refinan el residuo suave.
- **Experto físico `Phys96_v2a` (`ISOR-Phys96`):** calibrador puramente físico sin dependencias de `Ridge` del benchmark (regresión monotónica isotónica + Ridge estabilizado por pares sobre los predictores psicométricos al `96 %`). Mejora la estabilidad entre rates (`SlopeMAE 0.2363`) y aporta soporte estructural en los extremos.
- **Pesos aprendidos por zona:** en la banda media (`13.4–15.0`), domina el equilibrio árbol + núcleo (`G_Hub45: 0.4805`, `RK32_tARD: 0.4199`, `Phys96_v2a: 0.0676`, `S32_top65: 0.0215`, `G_L1: 0.0103`); en la periferia (`< 12.6` y `> 15.8`), el control pasa suavemente a extrapoladores continuos (`RK32_tARD: 0.6701`, `S32_top65: 0.2190`, `Phys96_v2a: 0.1110`), evitando los escalones planos de los árboles fuera del dominio central.

### 2.4 Controles de generalización y auditoría de packs
- **Control limpio `REF-B` (`E4_T6_REFB_clean`):** variante idéntica eliminando **toda variable `dp` de entrada `X`** (`0` columnas `dp`). Logra `0.1664 MAE` (`72.69 %` raw en `1,106`), **`0.1202 MAE`** en `OOS616` y `34/48` en packs disjuntos, demostrando que las ganancias provienen de las señales físicas/temporales y no de memorizar la predicción previa de `ISOR`.
- **Auditoría de solapamiento de packs:** la verificación por huella de contenido detectó que `104 / 152` packs oficiales coinciden por mapa base con `bench_1280`; por ello en `3.3.1` se reportan también los subconjuntos **100 % disjuntos por contenido** (`pk48_disj = 48` packs oficiales y `pr1274_disj = 1,274` mapas de práctica).

### 2.5 Hipótesis probadas y descartadas en `E3–E4`

| Hipótesis evaluada | Resultado OOF (`1,106`) | Decisión y motivo |
| --- | --- | --- |
| Reemplazar Ridge legado del backbone (`E8 REF-C`) | `0.1840` (`E4-lab`) / `0.2113` (`T7`) | Degrada `-0.022` a `-0.050` DP globales; la base lineal `Ridge` conserva la calibración física media |
| Selección Top-K sobre residuo con árbol directo (`E2_ressel`) | `0.1714` / `70.98 %` (`120/152`) | Perdió calibración de nivel global frente a mantener características de nivel y residuo separadas |
| Supervisión débil / intervalo de `practice_1343` en núcleo (`E6`/`F3`) | `0.1783` / `66.64 %` (`E6`) | Mejoró `practice` o `course` aislado pero desplazó calibración del benchmark `<= 0.20` (`-2..5 pp`) |
| Entrenamiento plano en todo `1..20` sin compuerta MoE (`E4_fullsc`) | `0.1732` / `69.17 %` | Sin compuerta suave `MoE`, los extremos `< 10` y `17+` distorsionan los pesos de la banda media `13–15` |
| Sustituir Ridge+GBDT+SVR por `HistGBDT_L1` como 3er miembro en `E3` (`F1_3m` / `E5`) | `0.1656` (`71.88 %`) | Menor precisión `<= 0.20` que la combinación `GBDT + SVR` (`72.97 %`) y que el MoE de 5 expertos (`73.42 %`) |
| Degradar o eliminar `Phys96_v2a` del MoE (`E4_T5_MoE_noP96`) | `SlopeMAE 0.2453` (`+0.010`) | Sin `Phys96_v2a` empeora la coherencia de pendiente entre rates y los `48` packs disjuntos (`0.4248` vs `0.4124`) |

---

## 3. Los resultados que hemos obtenido

### 3.1 Progresión de versiones de ISOR y auditoría E4

Nota sobre precisión de reporte: en benchmark CSV (`ISOR.csv`, `isor_2611.csv`, `isor_2911.csv`) `got` se redondea a `2` decimales (`f"{val:.2f}"`), lo que en errores límite (`0.201–0.204`) desplaza `<= 0.20` respecto a OOF sin redondeo (`72.42 %` raw vs `73.42 %` CSV). `ISOR B0` mide el modelo `3.3` exacto bajo partición estricta `5×4 Song-Group`.

| Conjunto / Métrica | ISOR 3.3 (`ISOR.csv`) | ISOR B0 (`3.3` Song-Group) | ISOR E2 (`A8b`) | ISOR E3 (`isor_2611`) | **ISOR 3.3.1 (E4, `isor_2911`)** |
| --- | --- | --- | --- | --- | --- |
| 1,106 compartidos (MAE / `<= 0.20`) | 0.1741 / 71.79 % | 0.1749 / 69.26 % | 0.1699 / 71.16 % | 0.1657 / 72.97 % (raw 72.24 %) | **0.1617 / 73.42 %** (raw 72.42 %) |
| Cola `abs(err) > 0.50` (`1,106`) | 4.79 % | 4.52 % | 4.43 % | 4.43 % | **3.35 %** (raw 3.44 %) |
| 1,114 banda alta 11–17 (MAE / `<= 0.20`) | 0.1776 / 71.54 % | 0.1789 / 68.94 % | 0.1737 / 70.74 % | 0.1693 / 72.53 % | **0.1655 / 72.80 %** |
| 1,280 rice completo (MAE / `<= 0.20`) | 0.2047 / 67.27 % | 0.2055 / 65.00 % | 0.2015 / 66.56 % | 0.1979 / 68.05 % | **0.1950 / 68.12 %** |
| `OOS616` no vistos por Ridge (MAE / `<= 0.20`) | 0.1340 / 82.31 % | 0.1313 / 79.55 % | 0.1271 / 80.84 % | 0.1233 / 82.63 % | **0.1226 / 83.60 %** |
| 152 packs oficiales (OOF MAE / dans exactos) | 0.3341 / 120 | 0.3341 / 120 | 0.3262 / 121 | 0.3133 / 124 | **0.3049 / 125** (live: 0.3060 / 126) |

**Auditoría de arquitectura E4, packs disjuntos por contenido y pendientes (`5×4 Song-Group`):**

| Métrica de auditoría `E4` (5×4 OOF sin redondeo) | **ISOR 3.3.1 (`E4_T3_MoE_clean`)** | Sin `Phys96` (`E4_T5`) | 3-mem plano (`E4_T1`) | Control `REF-B` (0 `dp` en `X`) | Físico puro `Phys96_v2a` |
| --- | --- | --- | --- | --- | --- |
| 1,106 compartidos (MAE / `<= 0.20`) | **0.1617 / 72.42 %** | 0.1632 / 71.97 % | 0.1629 / 71.52 % | 0.1664 / 72.69 % | 0.2113 / 60.67 % |
| Cola `> 0.50` / `> 1.00` (`1,106`) | **3.44 % / 0.45 %** | 3.80 % / 0.45 % | 3.80 % / 0.45 % | 4.16 % / 0.72 % | 7.78 % / 1.08 % |
| `OLD 486` / `NEW 620` MAE | **0.2078 / 0.1256** | 0.2103 / 0.1264 | 0.2096 / 0.1263 | 0.2227 / 0.1223 | 0.2500 / 0.1811 |
| `OOS616` (MAE) / `1,280` (MAE) | **0.1225 / 0.1950** | 0.1231 / 0.1954 | 0.1232 / 0.1961 | 0.1202 / 0.2000 | 0.1795 / 0.2591 |
| `152` packs oficiales (OOF MAE / dans) | **0.3049 / 125** | 0.3040 / 126 | 0.3092 / 125 | 0.3152 / 120 | 0.4534 / 96 |
| `48` packs disjuntos por contenido (MAE / dans) | **0.4124 / 35** | 0.4248 / 34 | 0.4158 / 35 | 0.4070 / 34 | 0.5030 / 27 |
| `1,274` practice packs disjuntos (round acc) | **55.1 %** | 55.5 % | 55.5 % | 56.3 % | 52.9 % |
| Pendiente entre rates `420` pares (`SlopeMAE`) | **0.2357** | 0.2453 | 0.2391 | 0.2419 | 0.2363 |

### 3.2 Comparativa a escala completa Rice (`n = 1,280` mapas)

`ISOR` estima los **1,280 / 1,280 mapas rice (`100.0 %`)** desde `1st` hasta `Kappa+`. Los demás algoritmos devuelven `Invalid` o abstención fuera de su rango soportado, por lo que sus métricas reflejan únicamente su subconjunto cubierto (`n` indicado en la fila 1).

| Métrica (escala `1,280`) | ISOR 3.3 | ISOR E3 (`isor_2611`) | **ISOR 3.3.1 (E4)** | Koishi | Mixed | XDC1 | Roxy |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Cobertura sobre 1,280 rice | 1280 / 1,280 (100.0 %) | 1280 / 1,280 (100.0 %) | 1280 / 1,280 (100.0 %) | 1106 / 1,280 (86.4 %) | 1262 / 1,280 (98.6 %) | 1144 / 1,280 (89.4 %) | 1119 / 1,280 (87.4 %) |
| Exactitud `abs(err) <= 0.10` (sobre cubiertos) | 37.81 % | 41.02 % | 42.58 % | 42.68 % | 37.48 % | 39.77 % | 35.92 % |
| Exactitud `abs(err) <= 0.15` (sobre cubiertos) | 54.06 % | 57.11 % | 57.27 % | 58.86 % | 53.17 % | 54.90 % | 50.67 % |
| Exactitud `abs(err) <= 0.20` (benchmark) | 67.27 % | 68.05 % | 68.12 % | 70.89 % | 65.06 % | 66.87 % | 62.65 % |
| Error mediano (P50) | 0.1400 | 0.1300 | 0.1300 | 0.1225 | 0.1400 | 0.1400 | 0.1500 |
| Cola `abs(err) > 0.50` / `> 1.00` | 8.05 % / 1.41 % | 7.73 % / 1.25 % | 7.11 % / 1.33 % | 2.53 % / 0.09 % | 8.80 % / 1.27 % | 5.33 % / 0.52 % | 6.34 % / 1.34 % |
| MAE (sobre cubiertos) | 0.2047 | 0.1979 | 0.1950 | 0.1540 | 0.2075 | 0.1803 | 0.2093 |
| RMSE (sobre cubiertos) | 0.3107 | 0.3013 | 0.2949 | 0.2046 | 0.3020 | 0.2498 | 0.2966 |

### 3.3 Banda competitiva (`11–17`, `n = 1,114`) e intersección común de 5 algoritmos (`n = 1,101`)

**A. Banda competitiva alta `11–17` (`n = 1,114` mapas):**

| Métrica (`11–17`, `n = 1,114`) | ISOR 3.3 | ISOR E3 (`isor_2611`) | **ISOR 3.3.1 (E4)** | Koishi | Mixed | XDC1 | Roxy |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Cobertura en banda 11–17 (`n = 1,114`) | 1114 / 1,114 (100.0 %) | 1114 / 1,114 (100.0 %) | 1114 / 1,114 (100.0 %) | 1096 / 1,114 (98.4 %) | 1103 / 1,114 (99.0 %) | 1102 / 1,114 (98.9 %) | 1096 / 1,114 (98.4 %) |
| Exactitud `abs(err) <= 0.15` | 57.63 % | 61.31 % | 61.22 % | 59.40 % | 57.39 % | 55.81 % | 51.64 % |
| Exactitud `abs(err) <= 0.20` (benchmark) | 71.54 % | 72.53 % | 72.80 % | 71.53 % | 69.72 % | 67.97 % | 63.78 % |
| Cola `abs(err) > 0.50` | 5.03 % | 4.58 % | 3.59 % | 2.01 % | 3.99 % | 4.26 % | 5.02 % |
| MAE / RMSE | 0.1776 / 0.2682 | 0.1693 / 0.2549 | 0.1655 / 0.2446 | 0.1510 / 0.1996 | 0.1699 / 0.2275 | 0.1717 / 0.2314 | 0.1980 / 0.2740 |

**B. Intersección común exacta de los 5 algoritmos (`n = 1,101` mapas idénticos, `100 %` misma muestra):**

| Métrica (`n = 1,101` idénticos) | ISOR 3.3 | ISOR E3 | ISOR 3.3.1 (E4) | Koishi | Mixed | XDC1 | Roxy |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Cobertura común | 1,101 / 1,101 (100.0 %) | 1,101 / 1,101 (100.0 %) | 1,101 / 1,101 (100.0 %) | 1,101 / 1,101 (100.0 %) | 1,101 / 1,101 (100.0 %) | 1,101 / 1,101 (100.0 %) | 1,101 / 1,101 (100.0 %) |
| Exactitud `abs(err) <= 0.10` | 40.78 % | 44.78 % | **45.87 %** | 42.69 % | 41.05 % | 40.24 % | 36.33 % |
| Exactitud `abs(err) <= 0.15` | 57.77 % | 61.67 % | **61.85 %** | 58.95 % | 57.58 % | 55.68 % | 51.14 % |
| Exactitud `abs(err) <= 0.20` (benchmark) | 71.93 % | 73.12 % | **73.57 %** | 71.03 % | 69.85 % | 67.85 % | 63.31 % |
| Error mediano (P50) | 0.1300 | **0.1200** | **0.1200** | 0.1223 | 0.1300 | 0.1400 | 0.1500 |
| Exactitud `abs(err) <= 0.30` | 86.19 % | 86.83 % | 87.01 % | **88.19 %** | 84.65 % | 84.92 % | 79.29 % |
| Exactitud `abs(err) <= 0.50` | 95.37 % | 95.64 % | 96.64 % | **97.55 %** | 95.91 % | 95.46 % | 94.46 % |
| Cola `abs(err) > 0.50` | 4.63 % | 4.36 % | 3.36 % | **2.45 %** | 4.09 % | 4.54 % | 5.54 % |
| Cola extrema `abs(err) > 1.00` | 0.54 % | 0.45 % | 0.45 % | **0.09 %** | 0.27 % | 0.45 % | 0.82 % |
| MAE | 0.1730 | 0.1651 | 0.1612 | **0.1534** | 0.1704 | 0.1743 | 0.2019 |
| RMSE | 0.2538 | 0.2406 | 0.2310 | **0.2034** | 0.2310 | 0.2392 | 0.2814 |

### 3.4 Comparativas individuales 1 vs 1 (únicamente en mapas compartidos)

#### 3.4.1 `ISOR 3.3.1` vs `Koishi` (`n = 1,106` mapas compartidos)
Evaluación **exclusivamente** sobre los `n = 1,106` mapas donde **ambos** (`ISOR` y `Koishi`) producen estimación numérica válida. Comparativa global entre `3.3.1 (E4)` y `Koishi`: `4/10` métricas globales favorables, `3/7` bandas por exactitud `abs(err) <= 0.20` y `3/5` patrones; cara a cara mapa a mapa: **549–557** (0 empates, **49.64 %** sin empates), frente a 49.73 % en `E3` y 47.38 % en `3.3`.

| Métrica (`n = 1,106` compartidos) | ISOR 3.3 | ISOR E3 (`isor_2611`) | **ISOR 3.3.1 (E4)** | Koishi | Diferencia (`3.3.1` vs `Koishi`) |
| --- | --- | --- | --- | --- | --- |
| Exactitud `abs(err) <= 0.10` | 40.69 % | 44.67 % | **45.75 %** | 42.68 % | +3.07 pp |
| Exactitud `abs(err) <= 0.15` | 57.69 % | 61.57 % | **61.75 %** | 58.86 % | +2.89 pp |
| Exactitud `abs(err) <= 0.20` (benchmark) | 71.79 % | 72.97 % | **73.42 %** | 70.89 % | +2.53 pp |
| Error mediano (P50) | 0.1300 | 0.1200 | **0.1200** | 0.1225 | -0.0025 |
| Exactitud `abs(err) <= 0.30` | 85.99 % | 86.62 % | 86.89 % | **88.16 %** | -1.27 pp |
| Exactitud `abs(err) <= 0.50` | 95.21 % | 95.57 % | 96.65 % | **97.47 %** | -0.81 pp |
| Cola `abs(err) > 0.50` | 4.79 % | 4.43 % | 3.35 % | **2.53 %** | +0.81 pp |
| Cola extrema `abs(err) > 1.00` | 0.54 % | 0.45 % | 0.45 % | **0.09 %** | +0.36 pp |
| MAE | 0.1741 | 0.1657 | 0.1617 | **0.1540** | +0.0078 |
| RMSE | 0.2556 | 0.2412 | 0.2316 | **0.2046** | +0.0270 |
| Subconjunto `OLD` (`n = 486`, MAE / `<= 0.20`) | 0.2181 / 58.64 % | 0.2151 / 60.70 % | 0.2077 / 60.70 % | 0.1422 / 72.84 % | +0.0656 / -12.14 pp |
| Subconjunto `NEW` (`n = 620`, MAE / `<= 0.20`) | 0.1397 / 82.10 % | 0.1271 / 82.58 % | **0.1257 / 83.39 %** | 0.1632 / 69.35 % | -0.0375 / +14.03 pp |
| Cara a cara mapa a mapa (G–P–E) | 524–582–0 (47.38 %) | 550–556–0 (49.73 %) | 549–557–0 (**49.64 %**) | 557–549–0 (50.36 %) | -8 |

**Desglose por banda (`ISOR 3.3.1` vs `Koishi`, `n = 1,106`)**

| Banda | `n` | `3.3.1` MAE / `<= 0.20` | `E3` MAE / `<= 0.20` | `Koishi` MAE / `<= 0.20` | Ganador (`<= 0.20`) |
| --- | --- | --- | --- | --- | --- |
| `< 12` | 34 | 0.3412 / 38.24 % | 0.4074 / 26.47 % | 0.2532 / 44.12 % | Koishi (+5.88 pp) |
| `12–13` | 62 | 0.2984 / 50.00 % | 0.3006 / 45.16 % | 0.1765 / 62.90 % | Koishi (+12.90 pp) |
| `13–14` | 253 | 0.1692 / 71.15 % | 0.1671 / 71.54 % | 0.1488 / 73.52 % | Koishi (+2.37 pp) |
| `14–15` | 608 | 0.1283 / 81.09 % | 0.1300 / 80.92 % | 0.1498 / 72.53 % | ISOR (+8.55 pp) |
| `15–16` | 97 | 0.1736 / 64.95 % | 0.1873 / 62.89 % | 0.1162 / 79.38 % | Koishi (+14.43 pp) |
| `16–17` | 46 | 0.2065 / 58.70 % | 0.2024 / 71.74 % | 0.1669 / 56.52 % | ISOR (+2.17 pp) |
| `17+` | 6 | 0.2750 / 83.33 % | 0.3417 / 50.00 % | 0.5065 / 0.00 % | ISOR (+83.33 pp) |

**Desglose por patrón (`ISOR 3.3.1` vs `Koishi`, `n = 1,106`)**

| Patrón | `n` | `3.3.1` MAE / `<= 0.20` | `E3` MAE / `<= 0.20` | `Koishi` MAE / `<= 0.20` | Ganador (`<= 0.20`) |
| --- | --- | --- | --- | --- | --- |
| `stamina` | 282 | 0.1416 / 80.50 % | 0.1482 / 78.72 % | 0.1369 / 75.18 % | ISOR (+5.32 pp) |
| `tech` | 206 | 0.1757 / 70.39 % | 0.1815 / 71.36 % | 0.1751 / 63.59 % | ISOR (+6.80 pp) |
| `jack` | 355 | 0.1545 / 76.34 % | 0.1542 / 76.62 % | 0.1472 / 72.96 % | ISOR (+3.38 pp) |
| `speed` | 250 | 0.1777 / 66.00 % | 0.1838 / 64.40 % | 0.1659 / 69.60 % | Koishi (+3.60 pp) |
| `course` | 13 | 0.2685 / 30.77 % | 0.2654 / 38.46 % | 0.1443 / 61.54 % | Koishi (+30.77 pp) |

#### 3.4.2 `ISOR 3.3.1` vs `XDC1` (`n = 1,144` mapas compartidos)
Evaluación **exclusivamente** sobre los `n = 1,144` mapas donde **ambos** (`ISOR` y `XDC1`) producen estimación numérica válida. Comparativa global entre `3.3.1 (E4)` y `XDC1`: `10/10` métricas globales favorables, `5/7` bandas por exactitud `abs(err) <= 0.20` y `5/5` patrones; cara a cara mapa a mapa: **574–525** (45 empates, **52.23 %** sin empates), frente a 51.81 % en `E3` y 50.09 % en `3.3`.

| Métrica (`n = 1,144` compartidos) | ISOR 3.3 | ISOR E3 (`isor_2611`) | **ISOR 3.3.1 (E4)** | XDC1 | Diferencia (`3.3.1` vs `XDC1`) |
| --- | --- | --- | --- | --- | --- |
| Exactitud `abs(err) <= 0.10` | 39.95 % | 43.62 % | **45.10 %** | 39.77 % | +5.33 pp |
| Exactitud `abs(err) <= 0.15` | 56.91 % | 60.66 % | **60.75 %** | 54.90 % | +5.86 pp |
| Exactitud `abs(err) <= 0.20` (benchmark) | 70.98 % | 72.12 % | **72.20 %** | 66.87 % | +5.33 pp |
| Error mediano (P50) | 0.1400 | 0.1200 | **0.1200** | 0.1400 | -0.0200 |
| Exactitud `abs(err) <= 0.30` | 85.05 % | 85.75 % | **85.75 %** | 83.74 % | +2.01 pp |
| Exactitud `abs(err) <= 0.50` | 94.58 % | 94.93 % | **95.89 %** | 94.67 % | +1.22 pp |
| Cola `abs(err) > 0.50` | 5.42 % | 5.07 % | **4.11 %** | 5.33 % | -1.22 pp |
| Cola extrema `abs(err) > 1.00` | 0.52 % | 0.44 % | **0.44 %** | 0.52 % | -0.09 pp |
| MAE | 0.1793 | 0.1710 | **0.1674** | 0.1803 | -0.0129 |
| RMSE | 0.2627 | 0.2482 | **0.2397** | 0.2498 | -0.0101 |
| Subconjunto `OLD` (`n = 522`, MAE / `<= 0.20`) | 0.2259 / 58.05 % | 0.2224 / 59.96 % | 0.2163 / 59.20 % | 0.2239 / 57.09 % | -0.0076 / +2.11 pp |
| Subconjunto `NEW` (`n = 622`, MAE / `<= 0.20`) | 0.1402 / 81.83 % | 0.1277 / 82.32 % | **0.1263 / 83.12 %** | 0.1437 / 75.08 % | -0.0174 / +8.04 pp |
| Cara a cara mapa a mapa (G–P–E) | 548–546–50 (50.09 %) | 572–532–40 (51.81 %) | 574–525–45 (**52.23 %**) | 525–574–45 (47.77 %) | +49 |

**Desglose por banda (`ISOR 3.3.1` vs `XDC1`, `n = 1,144`)**

| Banda | `n` | `3.3.1` MAE / `<= 0.20` | `E3` MAE / `<= 0.20` | `XDC1` MAE / `<= 0.20` | Ganador (`<= 0.20`) |
| --- | --- | --- | --- | --- | --- |
| `< 12` | 57 | 0.3426 / 38.60 % | 0.3754 / 36.84 % | 0.4363 / 33.33 % | ISOR (+5.26 pp) |
| `12–13` | 62 | 0.2984 / 50.00 % | 0.3006 / 45.16 % | 0.3023 / 33.87 % | ISOR (+16.13 pp) |
| `13–14` | 254 | 0.1698 / 70.87 % | 0.1677 / 71.26 % | 0.1681 / 67.32 % | ISOR (+3.54 pp) |
| `14–15` | 609 | 0.1286 / 80.95 % | 0.1303 / 80.79 % | 0.1413 / 74.71 % | ISOR (+6.24 pp) |
| `15–16` | 97 | 0.1736 / 64.95 % | 0.1873 / 62.89 % | 0.1878 / 65.98 % | XDC1 (+1.03 pp) |
| `16–17` | 46 | 0.2065 / 58.70 % | 0.2024 / 71.74 % | 0.2472 / 54.35 % | ISOR (+4.35 pp) |
| `17+` | 19 | 0.2974 / 52.63 % | 0.3200 / 47.37 % | 0.2258 / 52.63 % | Empate |

**Desglose por patrón (`ISOR 3.3.1` vs `XDC1`, `n = 1,144`)**

| Patrón | `n` | `3.3.1` MAE / `<= 0.20` | `E3` MAE / `<= 0.20` | `XDC1` MAE / `<= 0.20` | Ganador (`<= 0.20`) |
| --- | --- | --- | --- | --- | --- |
| `stamina` | 289 | 0.1469 / 79.58 % | 0.1551 / 77.51 % | 0.1567 / 72.66 % | ISOR (+6.92 pp) |
| `tech` | 214 | 0.1827 / 68.69 % | 0.1865 / 70.56 % | 0.1929 / 59.81 % | ISOR (+8.88 pp) |
| `jack` | 361 | 0.1573 / 75.35 % | 0.1554 / 76.18 % | 0.1635 / 73.13 % | ISOR (+2.22 pp) |
| `speed` | 263 | 0.1841 / 65.02 % | 0.1890 / 63.88 % | 0.2043 / 60.84 % | ISOR (+4.18 pp) |
| `course` | 17 | 0.2794 / 35.29 % | 0.2953 / 41.18 % | 0.4071 / 17.65 % | ISOR (+17.65 pp) |

#### 3.4.3 `ISOR 3.3.1` vs `Mixed` (`n = 1,262` mapas compartidos)
Evaluación **exclusivamente** sobre los `n = 1,262` mapas donde **ambos** (`ISOR` y `Mixed`) producen estimación numérica válida. Comparativa global entre `3.3.1 (E4)` y `Mixed`: `10/10` métricas globales favorables, `3/7` bandas por exactitud `abs(err) <= 0.20` y `5/5` patrones; cara a cara mapa a mapa: **682–543** (37 empates, **55.67 %** sin empates), frente a 55.05 % en `E3` y 52.30 % en `3.3`.

| Métrica (`n = 1,262` compartidos) | ISOR 3.3 | ISOR E3 (`isor_2611`) | **ISOR 3.3.1 (E4)** | Mixed | Diferencia (`3.3.1` vs `Mixed`) |
| --- | --- | --- | --- | --- | --- |
| Exactitud `abs(err) <= 0.10` | 38.11 % | 41.36 % | **43.03 %** | 37.48 % | +5.55 pp |
| Exactitud `abs(err) <= 0.15` | 54.44 % | 57.69 % | **57.84 %** | 53.17 % | +4.68 pp |
| Exactitud `abs(err) <= 0.20` (benchmark) | 67.83 % | 68.78 % | **68.78 %** | 65.06 % | +3.72 pp |
| Error mediano (P50) | 0.1400 | 0.1300 | **0.1300** | 0.1400 | -0.0100 |
| Exactitud `abs(err) <= 0.30` | 81.93 % | 82.49 % | **82.41 %** | 79.16 % | +3.25 pp |
| Exactitud `abs(err) <= 0.50` | 92.63 % | 92.95 % | **93.58 %** | 91.20 % | +2.38 pp |
| Cola `abs(err) > 0.50` | 7.37 % | 7.05 % | **6.42 %** | 8.80 % | -2.38 pp |
| Cola extrema `abs(err) > 1.00` | 0.87 % | 0.79 % | **0.87 %** | 1.27 % | -0.40 pp |
| MAE | 0.1962 | 0.1889 | **0.1864** | 0.2075 | -0.0211 |
| RMSE | 0.2875 | 0.2759 | **0.2715** | 0.3020 | -0.0305 |
| Subconjunto `OLD` (`n = 640`, MAE / `<= 0.20`) | 0.2505 / 54.22 % | 0.2484 / 55.62 % | 0.2447 / 54.84 % | 0.2651 / 54.84 % | -0.0204 / +0.00 pp |
| Subconjunto `NEW` (`n = 622`, MAE / `<= 0.20`) | 0.1402 / 81.83 % | 0.1277 / 82.32 % | **0.1263 / 83.12 %** | 0.1483 / 75.56 % | -0.0219 / +7.56 pp |
| Cara a cara mapa a mapa (G–P–E) | 637–581–44 (52.30 %) | 670–547–45 (55.05 %) | 682–543–37 (**55.67 %**) | 543–682–37 (44.33 %) | +139 |

**Desglose por banda (`ISOR 3.3.1` vs `Mixed`, `n = 1,262`)**

| Banda | `n` | `3.3.1` MAE / `<= 0.20` | `E3` MAE / `<= 0.20` | `Mixed` MAE / `<= 0.20` | Ganador (`<= 0.20`) |
| --- | --- | --- | --- | --- | --- |
| `< 12` | 175 | 0.3615 / 36.57 % | 0.3671 / 36.57 % | 0.4811 / 29.14 % | ISOR (+7.43 pp) |
| `12–13` | 62 | 0.2984 / 50.00 % | 0.3006 / 45.16 % | 0.2526 / 43.55 % | ISOR (+6.45 pp) |
| `13–14` | 254 | 0.1698 / 70.87 % | 0.1677 / 71.26 % | 0.1609 / 72.83 % | Mixed (+1.97 pp) |
| `14–15` | 609 | 0.1286 / 80.95 % | 0.1303 / 80.79 % | 0.1499 / 73.73 % | ISOR (+7.22 pp) |
| `15–16` | 97 | 0.1736 / 64.95 % | 0.1873 / 62.89 % | 0.1677 / 72.16 % | Mixed (+7.22 pp) |
| `16–17` | 46 | 0.2065 / 58.70 % | 0.2024 / 71.74 % | 0.2202 / 60.87 % | Mixed (+2.17 pp) |
| `17+` | 19 | 0.2974 / 52.63 % | 0.3200 / 47.37 % | 0.1826 / 57.89 % | Mixed (+5.26 pp) |

**Desglose por patrón (`ISOR 3.3.1` vs `Mixed`, `n = 1,262`)**

| Patrón | `n` | `3.3.1` MAE / `<= 0.20` | `E3` MAE / `<= 0.20` | `Mixed` MAE / `<= 0.20` | Ganador (`<= 0.20`) |
| --- | --- | --- | --- | --- | --- |
| `stamina` | 311 | 0.1643 / 76.21 % | 0.1708 / 73.95 % | 0.1799 / 73.31 % | ISOR (+2.89 pp) |
| `tech` | 237 | 0.2029 / 66.24 % | 0.2080 / 68.35 % | 0.2116 / 59.92 % | ISOR (+6.33 pp) |
| `jack` | 395 | 0.1787 / 71.39 % | 0.1759 / 72.15 % | 0.1965 / 69.62 % | ISOR (+1.77 pp) |
| `speed` | 285 | 0.1932 / 63.51 % | 0.1968 / 62.81 % | 0.2165 / 59.30 % | ISOR (+4.21 pp) |
| `course` | 34 | 0.3050 / 32.35 % | 0.3074 / 35.29 % | 0.4841 / 20.59 % | ISOR (+11.76 pp) |

#### 3.4.4 `ISOR 3.3.1` vs `Roxy` (`n = 1,119` mapas compartidos)
Evaluación **exclusivamente** sobre los `n = 1,119` mapas donde **ambos** (`ISOR` y `Roxy`) producen estimación numérica válida. Comparativa global entre `3.3.1 (E4)` y `Roxy`: `10/10` métricas globales favorables, `5/7` bandas por exactitud `abs(err) <= 0.20` y `4/5` patrones; cara a cara mapa a mapa: **666–411** (42 empates, **61.84 %** sin empates), frente a 60.83 % en `E3` y 57.70 % en `3.3`.

| Métrica (`n = 1,119` compartidos) | ISOR 3.3 | ISOR E3 (`isor_2611`) | **ISOR 3.3.1 (E4)** | Roxy | Diferencia (`3.3.1` vs `Roxy`) |
| --- | --- | --- | --- | --- | --- |
| Exactitud `abs(err) <= 0.10` | 40.57 % | 44.24 % | **45.58 %** | 35.92 % | +9.65 pp |
| Exactitud `abs(err) <= 0.15` | 57.55 % | 61.22 % | **61.30 %** | 50.67 % | +10.63 pp |
| Exactitud `abs(err) <= 0.20` (benchmark) | 71.58 % | 72.56 % | **72.83 %** | 62.65 % | +10.19 pp |
| Error mediano (P50) | 0.1300 | 0.1200 | **0.1200** | 0.1500 | -0.0300 |
| Exactitud `abs(err) <= 0.30` | 85.70 % | 86.33 % | **86.33 %** | 78.46 % | +7.86 pp |
| Exactitud `abs(err) <= 0.50` | 94.82 % | 95.08 % | **95.98 %** | 93.66 % | +2.32 pp |
| Cola `abs(err) > 0.50` | 5.18 % | 4.92 % | **4.02 %** | 6.34 % | -2.32 pp |
| Cola extrema `abs(err) > 1.00` | 0.54 % | 0.45 % | **0.45 %** | 1.34 % | -0.89 pp |
| MAE | 0.1764 | 0.1689 | **0.1656** | 0.2093 | -0.0437 |
| RMSE | 0.2595 | 0.2465 | **0.2390** | 0.2966 | -0.0576 |
| Subconjunto `OLD` (`n = 499`, MAE / `<= 0.20`) | 0.2220 / 58.52 % | 0.2208 / 60.12 % | 0.2151 / 59.72 % | 0.2400 / 58.32 % | -0.0248 / +1.40 pp |
| Subconjunto `NEW` (`n = 620`, MAE / `<= 0.20`) | 0.1397 / 82.10 % | 0.1271 / 82.58 % | **0.1257 / 83.39 %** | 0.1846 / 66.13 % | -0.0589 / +17.26 pp |
| Cara a cara mapa a mapa (G–P–E) | 622–456–41 (57.70 %) | 660–425–34 (60.83 %) | 666–411–42 (**61.84 %**) | 411–666–42 (38.16 %) | +255 |

**Desglose por banda (`ISOR 3.3.1` vs `Roxy`, `n = 1,119`)**

| Banda | `n` | `3.3.1` MAE / `<= 0.20` | `E3` MAE / `<= 0.20` | `Roxy` MAE / `<= 0.20` | Ganador (`<= 0.20`) |
| --- | --- | --- | --- | --- | --- |
| `< 12` | 50 | 0.3740 / 36.00 % | 0.4034 / 32.00 % | 0.5098 / 24.00 % | ISOR (+12.00 pp) |
| `12–13` | 61 | 0.2951 / 50.82 % | 0.2982 / 45.90 % | 0.2615 / 55.74 % | Roxy (+4.92 pp) |
| `13–14` | 253 | 0.1692 / 71.15 % | 0.1671 / 71.54 % | 0.1961 / 68.77 % | ISOR (+2.37 pp) |
| `14–15` | 608 | 0.1283 / 81.09 % | 0.1300 / 80.92 % | 0.1860 / 63.65 % | ISOR (+17.43 pp) |
| `15–16` | 97 | 0.1736 / 64.95 % | 0.1873 / 62.89 % | 0.1789 / 69.07 % | Roxy (+4.12 pp) |
| `16–17` | 46 | 0.2065 / 58.70 % | 0.2024 / 71.74 % | 0.2265 / 56.52 % | ISOR (+2.17 pp) |
| `17+` | 4 | 0.3575 / 75.00 % | 0.4575 / 25.00 % | 0.5600 / 25.00 % | ISOR (+50.00 pp) |

**Desglose por patrón (`ISOR 3.3.1` vs `Roxy`, `n = 1,119`)**

| Patrón | `n` | `3.3.1` MAE / `<= 0.20` | `E3` MAE / `<= 0.20` | `Roxy` MAE / `<= 0.20` | Ganador (`<= 0.20`) |
| --- | --- | --- | --- | --- | --- |
| `stamina` | 288 | 0.1454 / 79.86 % | 0.1533 / 77.78 % | 0.1844 / 69.44 % | ISOR (+10.42 pp) |
| `tech` | 208 | 0.1806 / 69.71 % | 0.1852 / 71.15 % | 0.2219 / 60.10 % | ISOR (+9.62 pp) |
| `jack` | 358 | 0.1581 / 75.70 % | 0.1552 / 76.54 % | 0.2039 / 64.25 % | ISOR (+11.45 pp) |
| `speed` | 251 | 0.1808 / 65.74 % | 0.1858 / 64.14 % | 0.2241 / 56.57 % | ISOR (+9.16 pp) |
| `course` | 14 | 0.2750 / 28.57 % | 0.2921 / 35.71 % | 0.4036 / 28.57 % | Empate |

### 3.5 Resumen final comparativo entre algoritmos

| Algoritmo | Cobertura Rice (`1,280`) | MAE (`1,101`) | RMSE (`1,101`) | `<= 0.20` (`1,101`) | Cola `>0.50` / `>1.00` (`1,101`) | MAE par a par (`3.3.1` vs algo) | Balance 1 vs 1 de `ISOR 3.3.1` |
| --- | --- | --- | --- | --- | --- | --- | --- |
| **ISOR 3.3.1 (E4, `isor_2911`)** | 1,280 / 1,280 (100.0 %) | 0.1612 | 0.2310 | 73.57 % | 3.36 % / 0.45 % | 0.1950 / 68.12 % (`n=1,280`) | Referencia base del reporte |
| ISOR E3 (`isor_2611`) | 1,280 / 1,280 (100.0 %) | 0.1651 | 0.2406 | 73.12 % | 4.36 % / 0.45 % | 0.1979 / 68.05 % (`n=1,280`) | Versión previa (`isor_2611`) |
| ISOR 3.3 (`ISOR.csv`) | 1,280 / 1,280 (100.0 %) | 0.1730 | 0.2538 | 71.93 % | 4.63 % / 0.54 % | 0.2047 / 67.27 % (`n=1,280`) | Línea base (`3.3`) |
| Koishi | 1,106 / 1,280 (86.4 %) | 0.1534 | 0.2034 | 71.03 % | 2.45 % / 0.09 % | 0.1617 vs 0.1540 (`n=1,106`) | ISOR gana 549–557–0 (49.64 %) |
| Mixed | 1,262 / 1,280 (98.6 %) | 0.1704 | 0.2310 | 69.85 % | 4.09 % / 0.27 % | 0.1864 vs 0.2075 (`n=1,262`) | ISOR gana 682–543–37 (55.67 %) |
| XDC1 | 1,144 / 1,280 (89.4 %) | 0.1743 | 0.2392 | 67.85 % | 4.54 % / 0.45 % | 0.1674 vs 0.1803 (`n=1,144`) | ISOR gana 574–525–45 (52.23 %) |
| Roxy | 1,119 / 1,280 (87.4 %) | 0.2019 | 0.2814 | 63.31 % | 5.54 % / 0.82 % | 0.1656 vs 0.2093 (`n=1,119`) | ISOR gana 666–411–42 (61.84 %) |

---

## 4. Posibles fallas de estimación

Incluso tras la actualización `3.3.1 (E4)`, los resultados de validación señalan cuatro fuentes concretas de error o limitación operativa:

1. **Mapas `course` / medley multietapa (`n = 34` en `1,280`; `13` en `1,106`):** siguen siendo el patrón con mayor error relativo (`MAE 0.2671`, `30.8 %` en `<= 0.20`). Un dan course evalúa la resistencia a través de `4` mapas encadenados con cambios bruscos de estilo, mientras que un escalar global comprimido sobre todo el archivo no aísla individualmente la peor etapa ni su costo acumulado exacto.
2. **Divergencia sistemática en mapas históricos `OLD 486` vs `NEW 620`:** en los `620` mapas recientes, `ISOR 3.3.1` alcanza `MAE 0.1257` (`83.39 %` en `<= 0.20`) frente a `Koishi` (`0.1632` / `69.35 %`); sin embargo, sobre los `486` mapas históricos (`OLD`), `ISOR 3.3.1` marca `0.2077` (`60.70 %`) frente a `0.1422` de `Koishi`. Las etiquetas comunitarias de la generación `OLD` mezclan subgéneros hoy recalibrados, limitando cuánto puede comprimirse el error sin sobreajustar ruido histórico.
3. **Colas residuales y extremos fuera de `11–17`:** aunque la cola `> 0.50` se redujo un `30.2 %` frente a `3.3`, persisten `3.35 %` (`37/1,106` mapas) con `abs(err) > 0.50` y `5` casos (`0.45 %`) `> 1.00`. En packs oficiales `100 %` disjuntos (`pk48_disj`), el MAE alcanza `0.4124` (`35/48` en OOF; `0.4266` / `34/48` en runtime) debido en parte a la cuantización discreta a niveles enteros frente al consenso real de pack (`~0.2 DP`).
4. **Frontera LN y sensibilidad numérica de entrada:** `102` mapas Long Note (`ln`) quedan fuera del ámbito del modelo Rice (`rice_model.json`) y mantienen la salida base de `ISOR.csv`. Asimismo, la pequeña variación de hasta `0.01 DP` observada en espejos (`<= 0.01 DP` con invariancia `0.0e+00` en `e4_psych`/`slices`/`phys96`) proviene únicamente del redondeo y sensibilidad posicional heredada en `MSD/SR` al reflejar columnas.
