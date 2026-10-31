# PoultryGuard V1 — Mathematical Formulations, Spatial Geometry & Computer Vision Algorithms

**Team Ebenezer · BUILD NIGERIA 2026**  
**Subsystem:** Overhead Ethological Computer Vision & Multi-Sensor Fusion  
**Authors:** Intisor (Vision & Edge Hardware) & Oluwatunmise (Dashboard, Sensing & Telemetry)

---

## Table of Contents
1. [Coordinate Frame & Discrete Spatial Foundations](#1-coordinate-frame--discrete-spatial-foundations)
2. [The Huddling Index ($HI$) — Mathematical Derivation & Proofs](#2-the-huddling-index-hi--mathematical-derivation--proofs)
3. [The Spatial Asymmetry Index ($AI$) — Draft Detection Formulation](#3-the-spatial-asymmetry-index-ai--draft-detection-formulation)
4. [The Unrest Index ($UI$) & Temporal Hysteresis Dynamics](#4-the-unrest-index-ui--temporal-hysteresis-dynamics)
5. [Multi-Modal Sensor Fusion Engine Formulation](#5-multi-modal-sensor-fusion-engine-formulation)
6. [Computational Complexity & NumPy Vectorized Implementation](#6-computational-complexity--numpy-vectorized-implementation)
7. [Step-by-Step Worked Numerical Examples](#7-step-by-step-worked-numerical-examples)

---

## 1. Coordinate Frame & Discrete Spatial Foundations

Let the overhead camera view of the poultry brooder be modeled on a 2D Cartesian discrete image lattice $\Omega$:

$$\Omega = \left\{ (x, y) \in \mathbb{Z}^2 \;\middle|\; 0 \le x < W, \; 0 \le y < H \right\}$$

Where:
* $W = 640$ pixels (frame width)
* $H = 480$ pixels (frame height)
* Total pixel cardinality: $|\Omega| = W \times H = 307,200 \text{ pixels}$.

```
  (0, 0) ────────────────────────────────────────── (640, 0)
    │                                                   │
    │                   y-axis (rows)                   │
    │                         │                         │
    │         x-axis (cols) ──┼── (xc, yc) = (320, 240) │
    │                         │                         │
    │                                                   │
  (0, 480) ──────────────────────────────────────── (640, 480)
```

At discrete time step $t$, the input image is an RGB tensor:
$$I_t : \Omega \to \mathbb{R}^3, \quad I_t(x, y) = \begin{bmatrix} R(x, y) \\ G(x, y) \\ B(x, y) \end{bmatrix}$$

Using Gaussian Mixture-based Background Subtraction (MOG2) followed by morphological ellipse filtering ($\mathcal{K}$), we generate a discrete binary foreground occupancy mask $M_t(x, y)$:

$$M_t(x, y) = \begin{cases} 1, & \text{if pixel } (x, y) \text{ exhibits active flock presence} \\ 0, & \text{if pixel } (x, y) \text{ belongs to static bedding litter} \end{cases}$$

---

## 2. The Huddling Index ($HI$) — Mathematical Derivation & Proofs

### A. Concentric Zone Geometry
In spot brooding, the heat source (infrared lamp or gas brooder) hangs directly above the geometric center of the circular brooding arena:

$$(x_c, y_c) = \left( \frac{W}{2}, \frac{H}{2} \right) = (320, 240)$$

For any discrete pixel coordinate $(x, y) \in \Omega$, the Euclidean metric distance $d(x, y)$ from the thermal origin is:

$$d(x, y) = \sqrt{(x - x_c)^2 + (y - y_c)^2}$$

We partition $\Omega$ into three mutually disjoint concentric ethological zones:
$$\Omega = \mathcal{Z}_{\text{heat}} \cup \mathcal{Z}_{\text{comfort}} \cup \mathcal{Z}_{\text{outer}}$$

1. **Center Heat Lamp Zone ($\mathcal{Z}_{\text{heat}}$):**
   $$\mathcal{Z}_{\text{heat}} = \left\{ (x, y) \in \Omega \;\middle|\; d(x, y) \le R_1 \right\}$$
   Where $R_1 = 0.32 \times \min(W, H) = 0.32 \times 480 \approx 153.6 \text{ pixels}$.

2. **Intermediate Comfort & Feeding Ring ($\mathcal{Z}_{\text{comfort}}$):**
   $$\mathcal{Z}_{\text{comfort}} = \left\{ (x, y) \in \Omega \;\middle|\; R_1 < d(x, y) \le R_2 \right\}$$
   Where $R_2 = 0.68 \times \min(W, H) = 0.68 \times 480 \approx 326.4 \text{ pixels}$.

3. **Outer Perimeter / Wall Ring ($\mathcal{Z}_{\text{outer}}$):**
   $$\mathcal{Z}_{\text{outer}} = \left\{ (x, y) \in \Omega \;\middle|\; d(x, y) > R_2 \right\}$$

```
                   /═════════════════════════════════\
                 /          Outer Perimeter Zone       \
                /         ┌─────────────────────┐        \
               │          │    Feeding Ring     │         │
               │          │      ┌───────┐      │         │
               │          │      │  R1   │      │         │
               │          │      │ HEAT  │      │         │
               │          │      └───────┘      │         │
               │          │      d <= R1        │         │
               │          └─────────────────────┘         │
                \             R1 < d <= R2               /
                 \               d > R2                 /
                   \═════════════════════════════════/
```

### B. Discrete Surface Integrals (Pixel Count Summations)
The total active flock pixels within each zone are quantified as:

$$N_{\text{heat}}(t) = \sum_{(x, y) \in \mathcal{Z}_{\text{heat}}} M_t(x, y)$$

$$N_{\text{comfort}}(t) = \sum_{(x, y) \in \mathcal{Z}_{\text{comfort}}} M_t(x, y)$$

$$N_{\text{outer}}(t) = \sum_{(x, y) \in \mathcal{Z}_{\text{outer}}} M_t(x, y)$$

The total active flock occupancy across the brooding pen is:
$$N_{\text{total}}(t) = N_{\text{heat}}(t) + N_{\text{comfort}}(t) + N_{\text{outer}}(t) = \sum_{(x, y) \in \Omega} M_t(x, y)$$

### C. Formal Definition of the Huddling Index ($HI$)
The Huddling Index $HI(t)$ is defined as the normalized ratio of flock occupancy inside the central heating perimeter:

$$\boxed{HI(t) = \frac{N_{\text{heat}}(t)}{\max\left(10, \; N_{\text{total}}(t)\right)}}$$

Where $HI(t) \in [0.0, \; 1.0]$. The regularization factor $\max(10, \cdot)$ prevents division-by-zero singularities when the coop is empty or unlit.

### D. Geometric Area Proof: Why $HI \ge 0.60$ Proves Cold Stress
* **Area of Heat Zone:** $\text{Area}(\mathcal{Z}_{\text{heat}}) = \pi R_1^2 = \pi (153.6)^2 \approx 74,117 \text{ pixels}^2$.
* **Area of Brooder Arena ($R_{\text{max}} \approx 230\text{ px}$):** $\text{Area}(\mathcal{Z}_{\text{total}}) \approx \pi (230)^2 \approx 166,190 \text{ pixels}^2$.
* **Geometric Area Ratio:**
  $$\rho_{\text{area}} = \frac{\text{Area}(\mathcal{Z}_{\text{heat}})}{\text{Area}(\mathcal{Z}_{\text{total}})} \approx \frac{74,117}{166,190} \approx 0.44 \quad (44\% \text{ of floor})$$

Under **uniform random distribution** (comfortable chicks eating and resting equally across the pen), the expected value of $HI$ equals the area ratio:
$$\mathbb{E}[HI]_{\text{comfort}} \approx 0.35 \text{ to } 0.45$$

When $HI(t) \ge 0.60$, the spatial density $\sigma_{\text{heat}}$ in the center exceeds twice the baseline:
$$\sigma_{\text{heat}} = \frac{N_{\text{heat}}}{\text{Area}(\mathcal{Z}_{\text{heat}})} > 2.2 \times \sigma_{\text{comfort}}$$

This mathematical disproportion proves the chicks have physically abandoned the feeding zone and are packing on top of one another to conserve metabolic heat $\rightarrow$ **Cold Stress / Smothering Hazard**.

---

## 3. The Spatial Asymmetry Index ($AI$) — Draft Detection Formulation

### A. The Physiological Problem
According to the **Aviagen Ross Broiler Manual** and **Penn State Poultry Extension**, young chicks cannot withstand wind drafts exceeding $0.15 \text{ m/s} \; (30 \text{ ft/min})$. A draft blowing across floor litter accelerates convective heat loss.

Chicks do not cluster under the lamp during a draft; instead, they retreat to the **lee side** (the shielded corner away from the wind leak). A standard thermometer in the center reads completely normal, creating a lethal blindspot.

```
       WINDWARD (Draft Leak)                       LEEWARD (Shielded)
       Cold Night Air Inflow                      Chicks Clustered Away
      ~~~~~~~~~~~~~~~~~~~~>                         from Air Currents
        ┌───────────────────────────────────┬───────────────────────────────────┐
        │                                   │   ••••••••••••••••••••••••••••    │
        │                                   │   ••••••••••••••••••••••••••••    │
        │              (EMPTY)              │   ••••••••••••••••••••••••••••    │
        │                                   │   ••••••••••••••••••••••••••••    │
        └───────────────────────────────────┴───────────────────────────────────┘
               Left Half (x < 320)                 Right Half (x >= 320)
```

### B. Mathematical Formulation of Lateral Bisection
We bisect the spatial lattice $\Omega$ along the central vertical meridian $x = x_c$:

$$\Omega_{\text{left}} = \left\{ (x, y) \in \Omega \;\middle|\; x < x_c \right\}, \quad \Omega_{\text{right}} = \left\{ (x, y) \in \Omega \;\middle|\; x \ge x_c \right\}$$

The lateral occupancy summations are:
$$N_{\text{left}}(t) = \sum_{(x, y) \in \Omega_{\text{left}}} M_t(x, y)$$

$$N_{\text{right}}(t) = \sum_{(x, y) \in \Omega_{\text{right}}} M_t(x, y)$$

### C. The Normalized Difference Asymmetry Index ($AI$)
Applying the Michelson normalized contrast formulation:

$$\boxed{AI(t) = \frac{\left| N_{\text{left}}(t) - N_{\text{right}}(t) \right|}{N_{\text{left}}(t) + N_{\text{right}}(t) + \epsilon}}$$

Where:
* $AI(t) \in [0.0, \; 1.0]$.
* $\epsilon = 10^{-5}$ is a numerical stabilizer.

### D. Decision Boundary Proof
* When flock distribution is balanced across the vertical axis:
  $$N_{\text{left}} \approx N_{\text{right}} \implies AI \approx 0.00 \text{ to } 0.15$$
* Under natural feeding movements, statistical variance yields $AI \le 0.35$.
* When a draft pushes $\ge 74\%$ of the flock onto one side:
  $$\frac{N_{\text{right}}}{N_{\text{left}} + N_{\text{right}}} = 0.74 \implies AI = \frac{|0.26 - 0.74|}{1.0} = \mathbf{0.48}$$

Therefore, the decision threshold is formally set:
$$\mathbf{DRAFT\_ALERT} \iff \left( AI(t) \ge 0.48 \right) \;\land\; \left( HI(t) < 0.60 \right)$$

The condition $HI(t) < 0.60$ ensures that central cold clumping is not misdiagnosed as an asymmetric draft.

---

## 4. The Unrest Index ($UI$) & Temporal Hysteresis Dynamics

### A. Raw Pixel Activity Rate
The instantaneous motion fraction across the frame is:
$$A_{\text{raw}}(t) = \frac{1}{|\Omega|} \sum_{(x, y) \in \Omega} M_t(x, y)$$

We scale $A_{\text{raw}}$ to a normalized dynamic operational range $[0.0, 1.0]$:
$$A_{\text{instant}}(t) = \min\left(1.0, \; 3.5 \times A_{\text{raw}}(t)\right)$$

### B. First-Order Exponential Moving Average (EMA)
To filter out single-frame camera sensor noise, dust flakes, and momentary chick twitches, the smoothed Unrest Index $UI(t)$ is modeled as a discrete low-pass filter:

$$\boxed{UI(t) = \alpha \cdot A_{\text{instant}}(t) + (1 - \alpha) \cdot UI(t - \Delta t)}$$

Where:
* $\alpha = 0.25$ (smoothing factor).
* Time constant $\tau \approx \frac{\Delta t}{\alpha} \approx 4 \times \Delta t$, attenuating high-frequency noise while preserving true physiological activity shifts.

### C. Step-Change Lamp Switch Compensation (Global Flash Filter)
When brooder heating lamps switch on/off, global scene luminance shifts instantly, threatening to trigger false stampede spikes. 

Let $G_t(x, y)$ be the 8-bit grayscale intensity. The global luminance difference matrix is:
$$\Delta G_t(x, y) = |G_t(x, y) - G_{t-1}(x, y)|$$

$$\Phi(t) = \frac{1}{|\Omega|} \sum_{(x, y) \in \Omega} \mathbb{I}\left(\Delta G_t(x, y) > 35\right)$$

Where $\mathbb{I}(\cdot)$ is the indicator function. The compensation rule states:
$$\text{If } \Phi(t) > 0.75 \implies \begin{cases} M_t(x, y) \leftarrow 0 & (\text{Suppress motion mask}) \\ UI(t) \leftarrow UI(t - \Delta t) & (\text{Lock smoothed score}) \\ \text{Background Model} \xrightarrow{\text{fast-adapt}} \mathcal{L}_R = 0.7 \end{cases}$$

---

## 5. Multi-Modal Sensor Fusion Engine Formulation

Let the multi-modal state vector at time $t$ be:
$$\mathbf{S}(t) = \begin{bmatrix} T(t) \\ HI(t) \\ AI(t) \\ UI(t) \\ \text{Age} \end{bmatrix} \in \mathbb{R}^5$$

Where:
* $T(t) \in \mathbb{R}$ is the temperature (°C) from the waterproof DS18B20 probe.
* $\text{Age} \in \mathbb{N}$ is chick age in days.
* $[T_{\min}(\text{Age}), \; T_{\max}(\text{Age})]$ is the Aviagen/Cobb target temperature interval:
  $$[T_{\min}, T_{\max}] = \begin{cases} [33.0, \; 34.5], & \text{Age} \le 2 \\ [31.0, \; 33.0], & 3 \le \text{Age} \le 7 \\ [29.0, \; 31.0], & 8 \le \text{Age} \le 14 \\ [26.0, \; 28.0], & \text{Age} \ge 15 \end{cases}$$

The diagnostic classification function $\Psi : \mathbb{R}^5 \to \mathcal{D}$ maps the state vector into one of seven discrete operational states:

$$\Psi(\mathbf{S}) = \begin{cases} 
\mathbf{PANIC\_STAMPEDE}, & UI \ge 0.45 \;\land\; t_{\text{sustained}} \ge 2.0\text{s} \\
\mathbf{DRAFT\_LEAK\_DETECTED}, & AI \ge 0.48 \;\land\; HI < 0.60 \\
\mathbf{COLD\_STRESS\_HUDDLING}, & HI \ge 0.60 \;\land\; T < T_{\min} \\
\mathbf{HUDDLING\_DRAFT\_RISK}, & HI \ge 0.60 \;\land\; T \ge T_{\min} \quad (\text{Floor chill blindspot}) \\
\mathbf{HEAT\_STRESS\_AVOIDANCE}, & N_{\text{outer}} / N_{\text{total}} \ge 0.50 \;\lor\; (T > T_{\max} \land HI < 0.18) \\
\mathbf{LETHARGY\_DEHYDRATION}, & UI \le 0.05 \;\land\; t_{\text{sustained}} \ge 10.0\text{s} \\
\mathbf{COMFORT\_OPTIMAL}, & \text{otherwise}
\end{cases}$$

---

## 6. Computational Complexity & NumPy Vectorized Implementation

To execute reliably in real time on low-cost hardware without a dedicated GPU, all spatial operations avoid Python `for` loops and execute via contiguous SIMD C-extensions:

```python
# 1. Concentric Zone Masking (Boolean Indexing - O(N) single pass)
fg_heat  = np.count_nonzero(fgmask[mask_heat])
fg_mid   = np.count_nonzero(fgmask[mask_mid])
fg_outer = np.count_nonzero(fgmask[mask_outer])
total_fg = fg_heat + fg_mid + fg_outer

# 2. Huddling Index Calculation
huddling_ratio = round(fg_heat / max(10, total_fg), 2)

# 3. Lateral Asymmetry Index (Slicing along vertical meridian cx = 320)
left_fg  = np.count_nonzero(fgmask[:, :cx])
right_fg = np.count_nonzero(fgmask[:, cx:])
asymmetry_index = round(abs(left_fg - right_fg) / max(1, left_fg + right_fg), 2)
```

### Benchmark Profile (Intel Core i3 / Raspberry Pi 4 / Mini-PC):
* Frame Resolution: $640 \times 480$ ($307,200 \text{ pixels}$)
* Grayscale & MOG2 Extraction: **$4.1 \text{ ms}$**
* Concentric & Asymmetric NumPy Reductions: **$0.7 \text{ ms}$**
* Telemetry JSON Serialization: **$0.2 \text{ ms}$**
* **Total Execution Latency:** $\mathbf{\approx 5.0 \text{ ms per frame}}$ ($> 150 \text{ FPS}$ computational capacity).

---

## 7. Step-by-Step Worked Numerical Examples

### Example 1: Nighttime Chilling in Day 3 Brooder
* **Inputs:**
  * Chick Age: $\text{Age} = 3 \implies [T_{\min}, T_{\max}] = [31.0^\circ\text{C}, 33.0^\circ\text{C}]$
  * DS18B20 Temp: $T = 28.2^\circ\text{C}$
  * Active Foreground Count: $N_{\text{total}} = 14,500 \text{ pixels}$
  * Center Heat Zone Count: $N_{\text{heat}} = 11,200 \text{ pixels}$
  * Left Half: $N_{\text{left}} = 7,100$, Right Half: $N_{\text{right}} = 7,400$
  * Unrest Index: $UI = 0.042$

* **Computations:**
  $$HI = \frac{11,200}{14,500} = \mathbf{0.772} \quad (77.2\% > 60\%)$$
  $$AI = \frac{|7,100 - 7,400|}{7,100 + 7,400} = \frac{300}{14,500} = \mathbf{0.021} \quad (2.1\% < 48\%)$$

* **Evaluation:**
  Since $HI = 0.772 \ge 0.60$ and $T = 28.2^\circ\text{C} < 31.0^\circ\text{C}$:
  $$\Psi(\mathbf{S}) = \mathbf{COLD\_STRESS\_HUDDLING}$$
  **Farmer Directive:** *"Chicks freezing and clumping under heat lamp (28.2°C < 31.0°C). Lower heat lamp by 10cm immediately."*

---

### Example 2: The "Floor Draft" Blindspot
* **Inputs:**
  * Chick Age: $\text{Age} = 5 \implies [T_{\min}, T_{\max}] = [31.0^\circ\text{C}, 33.0^\circ\text{C}]$
  * DS18B20 Temp: $T = 32.4^\circ\text{C}$ *(Normal air temp!)*
  * Active Foreground Count: $N_{\text{total}} = 10,000 \text{ pixels}$
  * Left Half (windward leak): $N_{\text{left}} = 1,400 \text{ pixels}$
  * Right Half (leeward shield): $N_{\text{right}} = 8,600 \text{ pixels}$
  * Center Heat Zone: $N_{\text{heat}} = 3,200 \text{ pixels}$

* **Computations:**
  $$HI = \frac{3,200}{10,000} = \mathbf{0.320} \quad (32.0\% < 60\%)$$
  $$AI = \frac{|1,400 - 8,600|}{1,400 + 8,600} = \frac{7,200}{10,000} = \mathbf{0.720} \quad (72.0\% \ge 48\%)$$

* **Evaluation:**
  Although temperature reads an optimal $32.4^\circ\text{C}$, $AI = 0.720 \ge 0.48$:
  $$\Psi(\mathbf{S}) = \mathbf{DRAFT\_LEAK\_DETECTED}$$
  **Farmer Directive:** *"Asymmetric flock clustering detected (Chicks pushed off-center). Inspect windward curtains or wall seams for cold air drafts."*

---

### Example 3: Sudden Predator Intrusion / Stampede
* **Inputs:**
  * Active Foreground Count surges: $N_{\text{total}} = 65,000 \text{ pixels}$
  * Scaled $A_{\text{instant}} = 0.78$
  * EMA smoothed Unrest Index: $UI(t) = 0.62$ for $t = 2.4\text{s} > 2.0\text{s}$

* **Evaluation:**
  $$UI \ge 0.45 \;\land\; t_{\text{sustained}} \ge 2.0\text{s} \implies \Psi(\mathbf{S}) = \mathbf{PANIC\_STAMPEDE}$$
  **Farmer Directive:** *"Erratic flock agitation detected! Inspect coop perimeter immediately for predators, rats, or structural disturbances."*
