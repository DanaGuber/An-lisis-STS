
def detectar_fases(df, lado):
    """
    STS robusto para neurotípicos y neuropatológicos.

    Fases:
    sentado_inicial -> parandose -> parado -> sentandose -> sentado_final

    Basado principalmente en:
    - altura normalizada de cadera
    - velocidad de la altura de cadera
    - extensión de rodilla
    """

    from scipy.signal import savgol_filter
    import numpy as np

    sufijo = "der" if lado == "der" else "izq"
    col_y = f"cadera_{sufijo}_y_norm"

    y = df[col_y].values.astype(float)
    rod = df["angulo_rodilla"].values.astype(float)

    y = savgol_filter(y, 11, 2)

    alt = (y - np.nanmin(y)) / (np.nanmax(y) - np.nanmin(y) + 1e-9)

    vel = np.gradient(alt)
    vel = savgol_filter(vel, 11, 2)

    sentado = (alt < 0.25) & (rod < 110)
    parado = (alt > 0.75) & (rod > 150)

    idx_max = int(np.nanargmax(alt))

    fases = np.array(["transicion"] * len(df), dtype=object)

    for i in range(len(df)):

        if i < idx_max:

            if sentado[i]:
                fases[i] = "sentado_inicial"

            elif vel[i] > 0.003:
                fases[i] = "parandose"

            elif alt[i] > 0.65:
                fases[i] = "parado"

        else:

            if sentado[i]:
                fases[i] = "sentado_final"

            elif vel[i] < -0.003:
                fases[i] = "sentandose"

            elif alt[i] > 0.65:
                fases[i] = "parado"

    # rellenar huecos
    for _ in range(5):
        for i in range(1, len(fases)-1):
            if fases[i] == "transicion":
                if fases[i-1] == fases[i+1]:
                    fases[i] = fases[i-1]

    # último fallback
    for i in range(len(fases)):
        if fases[i] == "transicion":
            if i < idx_max:
                fases[i] = "parandose"
            else:
                fases[i] = "sentandose"

    return fases.tolist()
