# PoultryGuard V1 — Poultry Science, Ethology & Computer Vision Specification

**Project:** PoultryGuard V1 (Team Ebenezer · BUILD NIGERIA 2026)  
**Authors:** Intisor (Vision & Edge Hardware) & Oluwatunmise (Dashboard, Sensing & Telemetry)  
**Objective:** Comprehensive scientific documentation synthesizing primary poultry genetics guides, precision livestock farming (PLF) research, and Nigerian smallholder brooding constraints into an actionable multi-modal sensing engine.

---

## 1. Primary Poultry Genetics & Ethology Benchmarks

Broiler chicks during their first 7 to 10 days of life are **poikilothermic** (cannot self-regulate core body temperature) and depend entirely on the artificial thermal environment provided by the brooder.

According to primary breeder standards (**Aviagen Ross Broiler Management Manual** and **Cobb-Vantress Broiler Management Guide**), chick spatial distribution is the most accurate real-time indicator of environmental comfort:

```
┌─────────────────────────────────────────────────────────────────────────────────────────┐
│                      THE CANONICAL BROODER BEHAVIOR QUADRANT                            │
├───────────────────────────┬───────────────────────────┬─────────────────────────────────┤
│ Pattern & Overhead View   │ Physiological State       │ Breeder Diagnostic & Directives │
├───────────────────────────┼───────────────────────────┼─────────────────────────────────┤
│ 1. Uniform Dispersal      │ Optimal Thermal Comfort   │ Chicks evenly distributed.      │
│    •   •   •   •   •      │ (Core: 40.0°C – 40.6°C)   │ Alternating feeding, drinking,  │
│    •   ( LAMP )    •      │ Target: 32°C – 34°C air   │ and soft resting murmurs.       │
│    •   •   •   •   •      │                           │ ACTION: Maintain conditions.    │
├───────────────────────────┼───────────────────────────┼─────────────────────────────────┤
│ 2. Center Clumping        │ Chilling / Hypothermia    │ Chicks crowded tightly under    │
│            •              │ (Core < 39.5°C)           │ heat source. High-pitched cry.  │
│        ••(LAMP)••         │ High smothering risk      │ Refusal to forage ("starve-out")│
│            ••             │ (suffocation in pile)     │ ACTION: Lower lamp, seal drafts.│
├───────────────────────────┼───────────────────────────┼─────────────────────────────────┤
│ 3. Perimeter Ring         │ Overheating / Hyperthermia│ Chicks pushed to pen boundary.  │
│   •••••••••••••••••       │ (Core > 41.0°C)           │ Wings drooped, panting (open    │
│   •   ( LAMP )    •       │ Severe dehydration risk   │ beaks), silent distress.        │
│   •••••••••••••••••       │                           │ ACTION: Raise lamp, vent house. │
├───────────────────────────┼───────────────────────────┼─────────────────────────────────┤
│ 4. Asymmetric Cluster     │ Air Draft / Leakage       │ Chicks clustered on one side    │
│     \ \ \ (Cold Air)      │ Wind-chill effect         │ away from wind currents.        │
│          ( LAMP )  •••    │ Air velocity > 0.15 m/s   │ Thermometer may read normal!    │
│                    ••••   │                           │ ACTION: Seal curtain/wall leaks.│
└───────────────────────────┴───────────────────────────┴─────────────────────────────────┘
```

---

## 2. Temperature Schedule Curve (Age-Adaptive Targets)

Compiled from Aviagen Ross 308 & Cobb500 brooding specifications:

| Age (Days) | Growth Stage | Optimum Floor Temp (°C) | Optimum Air Temp at Chick Level (°C) | Acceptable Range (°C) | Relative Humidity (RH %) |
| :---: | :---: | :---: | :---: | :---: | :---: |
| **Day 1 – 2** | Day-Old Chick (DOC) | 32.0 – 34.0 | 33.0 – 34.5 | 32.0 – 35.0 | 60% – 70% |
| **Day 3 – 7** | Week 1 Brooding | 30.0 – 32.0 | 31.0 – 33.0 | 30.0 – 33.5 | 60% – 70% |
| **Day 8 – 14** | Week 2 Feathering | 28.0 – 30.0 | 29.0 – 31.0 | 28.0 – 31.5 | 55% – 65% |
| **Day 15 – 21**| Week 3 Grower Prep | 25.0 – 27.0 | 26.0 – 28.0 | 25.0 – 28.5 | 50% – 60% |

> **Critical Rule (Aviagen & Univ. of Georgia):** Air velocity at chick level during the first 10 days must remain **below 0.15 m/s (30 ft/min)**. Any draft causes convective wind-chill, effectively dropping perceived temperature by 3°C–5°C even if ambient thermometer reads 33°C.

---

## 3. Mathematical Formulations for Precision Livestock Farming (PLF)

PoultryGuard operationalizes peer-reviewed PLF computer vision algorithms (MDPI Animal Science, NIH PubMed, and Utrecht University PLF Research) into lightweight Python implementations:

### A. The Huddling Index ($HI$) & Concentric Spatial Partition
For a circular brooder viewed top-down with Center Heat Radius $R_1$ and Outer Boundary $R_2$:

$$HI = \frac{\sum_{(x,y) \in \text{Zone}_{\text{heat}}} \text{Mask}(x,y)}{\sum_{(x,y) \in \text{Zone}_{\text{total}}} \text{Mask}(x,y)}$$

- **$HI \ge 0.60$:** Severe Clumping $\rightarrow$ Cold Stress Alert.
- **$HI \le 0.18$ with Perimeter $\ge 0.50$:** Perimeter Avoidance $\rightarrow$ Heat Stress Alert.
- **$0.28 \le HI \le 0.52$:** Uniform Thermal Comfort.

### B. Spatial Asymmetry Index ($AI$) for Draft Detection
To catch asymmetric draft clustering (Canonical Pattern 4), the frame is bisected along Cartesian quadrants:

$$AI = \frac{|\text{Occupancy}_{\text{left}} - \text{Occupancy}_{\text{right}}|}{\text{Occupancy}_{\text{left}} + \text{Occupancy}_{\text{right}}}$$

- **$AI > 0.45$:** Flock is pushed to one side of the brooder $\rightarrow$ Draft / Air Leak Alert.

### C. The Unrest Index & Activity Flux ($UI$)
Calculated using morphological MOG2 background subtraction with Exponential Moving Average (EMA) smoothing:

$$A_{\text{instant}}(t) = \frac{1}{N_{\text{pixels}}} \sum_{(x,y)} \text{FG\_Mask}(x,y,t)$$

$$UI(t) = \alpha \cdot A_{\text{instant}}(t) + (1 - \alpha) \cdot UI(t-1), \quad \alpha = 0.25$$

**Temporal Hysteresis Thresholds:**
- $UI < 0.05$ sustained for $t > 15\text{s}$: Thermal Torpor / Lethargy Alert.
- $UI > 0.45$ sustained for $t > 2\text{s}$: Panic / Stampede Alert.
- Global Flash filter: if $\Delta \text{Luminance} > 75\%$ between frames, suppress motion spike (lamp switch compensation).

---

## 4. Multi-Modal Sensor Fusion Decision Matrix

By cross-verifying the **DS18B20 contact temperature sensor** with the **OV3660 overhead computer vision stream**, PoultryGuard eliminates the fatal blindspots of single-sensor systems:

| Condition | Ambient Temp ($T$) | Huddling Index ($HI$) | Asymmetry ($AI$) | Unrest Index ($UI$) | Multi-Modal Diagnosis | Actionable Farmer Directive |
| :---: | :---: | :---: | :---: | :---: | :--- | :--- |
| **1** | $32.0 \le T \le 34.5$ | $0.28 \le HI \le 0.52$ | $< 0.35$ | $0.15 \le UI \le 0.35$ | **`COMFORT_OPTIMAL`** | System nominal. Maintain current heating and ventilation. |
| **2** | $T < 31.0$ | $HI \ge 0.60$ | $< 0.35$ | $UI < 0.10$ | **`COLD_STRESS_HUDDLING`** | **Heater insufficient.** Lower heat lamp by 10cm or turn on auxiliary heat bulb. |
| **3** | $32.0 \le T \le 34.5$ | $HI \ge 0.60$ | $< 0.35$ | $UI < 0.10$ | **`FLOOR_DRAFT_OR_DAMP_LITTER`** | **Thermometer blindspot.** Air is warm, but floor litter is cold/damp. Check bedding. |
| **4** | Any | Any | $AI \ge 0.45$ | Any | **`ASYMMETRIC_DRAFT_DETECTED`** | **Air leak.** Chicks pushed off-center. Inspect curtains or walls on cold side. |
| **5** | $T > 34.5$ | $HI < 0.18$ | $< 0.35$ | $UI < 0.15$ | **`HEAT_STRESS_AVOIDANCE`** | **Overheating.** Raise heat lamp or open side ventilation curtains. |
| **6** | Any | Any | Any | $UI > 0.45$ (for >2s) | **`PANIC_STAMPEDE_HAZARD`** | **Predator / Panic.** Inspect coop perimeter immediately for rats, snakes, or noise. |
| **7** | Any | Any | Any | $UI < 0.04$ (for >10m)| **`LETHARGY_DEHYDRATION`** | **Health emergency.** Inspect drinking fonts for blockages or flock disease. |

---

## 5. Nigerian Smallholder Field Constraints & Engineering Mitigations

Smallholder poultry production in Nigeria faces distinct infrastructural challenges that shaped our design:

1. **Unstable Grid Power (NEPA / DisCo Outages):**
   - *Challenge:* Heating lamps drop out without warning, leading to rapid chick smothering in dark corners.
   - *Mitigation:* The 5V DC architecture allows the ESP32-S3 and sensors to run from a standard 5V power bank or mini DC UPS, maintaining continuous telemetry even when mains power fails.
2. **Dust & Feather Dander:**
   - *Challenge:* Brooder litter creates fine airborne particulate matter that coats optical surfaces.
   - *Mitigation:* Overhead top-down orientation ensures dust settles on the top/rear of the enclosure rather than the downward-pointing lens. Enclosed in an IP65 transparent electrical junction box (~₦1,500).
3. **High Ambient Afternoon Heat vs. Cold Nighttime Drafts:**
   - *Challenge:* Afternoon temperatures in Nigeria often exceed 35°C (heat stress), while 3:00 AM temperatures drop with strong drafts.
   - *Mitigation:* Age-adaptive thresholds in `app.py` automatically distinguish between afternoon perimeter avoidance and nighttime cold huddling, giving the farmer round-the-clock guidance.

---

## 6. Academic References & Industrial Citations

1. **Aviagen**, *"Ross Broiler Management Handbook: Environmental Control in Brooding"*, Aviagen Technical Publications, 2020.
2. **Cobb-Vantress**, *"Broiler Management Guide: Temperature and Chick Behavior Diagnostics"*, Cobb-Vantress Technical Services, 2022.
3. **Kansas State University Agricultural Experiment Station**, *"Evaluating Brooding Conditions Through Spatial Chick Behavior"*, Extension Publication EP-124, 2019.
4. **University of Georgia Cooperative Extension**, *"Poultry Housing Tips: Floor Temperature and Chick Performance in Early Brooding"*, Vol. 31, No. 4, 2021.
5. **Penn State Extension**, *"Brooding and Rearing Small Poultry Flocks"*, Agricultural Science Bulletin, 2023.
6. **Precision Livestock Farming (PLF) Research**, *"Computer vision-based detection of broiler spatial distribution and thermal comfort under spot-heating systems"*, Journal of Animal Science and Biotechnology & PubMed NIH (PMC8472912), 2021.
7. **Food and Agriculture Organization (FAO)**, *"Small-scale poultry production in tropical climates: Technical and operational guides"*, FAO Animal Production and Health Manual, 2018.

---

## 7. Modular Cellular (UART / GSM) Expansion Architecture & Off-Grid Roadmap

To ensure commercial viability across 100% of Nigerian poultry farming environments—including off-grid rural farming clusters in Ogun, Oyo, and Kaduna with zero Wi-Fi infrastructure—PoultryGuard specifies a modular **Cellular GSM/GPRS hardware expansion layer**.

```
  ┌────────────────────────────────────────────────────────────────────────┐
  │                   POULTRYGUARD MODULAR PRODUCT TIERS                   │
  ├───────────────────────────────────┬────────────────────────────────────┤
  │ PoultryGuard Base (Target: ₦19.5k) │ PoultryGuard Pro Add-on (+₦6.5k)   │
  ├───────────────────────────────────┼────────────────────────────────────┤
  │ • ESP32-S3 + OV3660 Camera        │ • SIM800L / A7670 Cellular Module  │
  │ • DS18B20 Temperature Probe       │ • SMA High-Gain Mast Antenna       │
  │ • Local Wi-Fi / Hotspot Streaming │ • LM2596 4.0V Buck + 1000µF Buffer │
  │ • Real-time Flask Web Dashboard   │ • Direct SMS Emergency Directives  │
  │ • Reverse Tunnel Remote Access    │ • 2:00 AM Automated Voice Call     │
  │ • Zero ongoing cellular cost      │ • Works on basic button phones     │
  └───────────────────────────────────┴────────────────────────────────────┘
```

### A. Electrical & Pinout Architecture (UART Interconnect)
* **ESP32-S3 Serial Port (UART1 / UART2):**
  * `TX Pin` (ESP32) $\to$ `RX Pin` (SIM800L)
  * `RX Pin` (ESP32) $\leftarrow$ `TX Pin` (SIM800L)
  * `GND` $\to$ Common System Ground
* **Power Regulation Subsystem:**
  * SIM800L operates at $3.8\text{V} - 4.2\text{V}$ and draws transient radio transmission bursts up to **$2.0\text{ Amperes}$** during communication with distant cell masts.
  * An onboard **LM2596 DC-DC step-down buck converter** steps 5V USB power down to $4.0\text{V}$.
  * A **$1000\mu\text{F} \text{ 16V}$ electrolytic capacitor** placed across `VCC` and `GND` absorbs RF current transients, preventing MCU brownouts.

### B. Standardized 3GPP AT Command Sequence for Critical Alerts

```text
// 1. Check registration on nearest telecom mast (MTN / Airtel / Glo)
ESP32 -> AT+CREG?
Modem <- +CREG: 0,1 (OK: Registered on Home Cellular Network)

// 2. Set SMS text mode
ESP32 -> AT+CMGF=1
Modem <- OK

// 3. Automated Emergency 2:00 AM Voice Call (Wakes the farmer during critical hypothermia)
ESP32 -> ATD+2348012345678;
Modem <- OK (Rings farmer's phone for 20 seconds, then hangs up)

// 4. Dispatch Prescriptive SMS Directive (Works on any basic Nokia/Itel phone)
ESP32 -> AT+CMGS="+2348012345678"
ESP32 -> "POULTRYGUARD CRITICAL: Brooder temp dropped to 27.8C. Chicks huddling tightly under lamp. Lower lamp by 10cm or seal side curtains immediately!" <Ctrl+Z>
Modem <- +CMGS: 182 (OK: Message Dispatched across Cellular Network)
```

### C. Competition Defense & Judge Pitch Script
When questioned on farm connectivity constraints:
> *"PoultryGuard operates on an offline-first hybrid model. In coops with Wi-Fi or phone hotspots, our secure reverse tunnel allows the farmer to view full live video from anywhere in the world without port-forwarding. 
> 
> For off-grid rural poultry farms with no Wi-Fi, PoultryGuard Pro integrates a low-cost ₦4,500 SIM800L cellular module. It communicates directly with the nearest telecom mast to send direct SMS alerts and dial the farmer's phone during 2:00 AM emergencies—ensuring 100% reachability even on a ₦5,000 basic button phone without data subscriptions."*
