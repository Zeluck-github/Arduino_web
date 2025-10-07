(() => {
  const dataElement = document.getElementById("app-data");
  const appData = dataElement ? JSON.parse(dataElement.textContent) : { pollInterval: 2000, regions: [] };

  const stateCache = new Map(appData.regions.map((region) => [region.id, { ...region, state: false }]));

  const regionList = document.getElementById("region-list");
  const refreshBtn = document.getElementById("refresh-btn");
  const allOnBtn = document.getElementById("all-on-btn");
  const allOffBtn = document.getElementById("all-off-btn");
  const statusBox = document.getElementById("connection-status");
  const lastUpdatedLabel = document.getElementById("last-updated");

  function setConnectionStatus(kind, message) {
    if (!statusBox) {
      return;
    }

    const [dot, text] = statusBox.children;
    if (dot) {
      dot.classList.remove("status-dot--ok", "status-dot--warning", "status-dot--error");
      if (kind === "ok") dot.classList.add("status-dot--ok");
      if (kind === "warning") dot.classList.add("status-dot--warning");
      if (kind === "error") dot.classList.add("status-dot--error");
    }

    if (text) {
      text.textContent = message;
    }
  }

  const toast = document.createElement("div");
  toast.className = "toast";
  document.body.appendChild(toast);
  let toastTimer = null;

  const mapContainer = document.getElementById("map");
  if (!mapContainer) {
    console.warn("Le conteneur de carte statique est introuvable.");
  }

  const regionPins = new Map();

  const REGION_PIN_POSITIONS = {
    1: { x: 53, y: 28 }, // Île-de-France
    2: { x: 39, y: 26 }, // Normandie
    3: { x: 54, y: 15 }, // Hauts-de-France
    4: { x: 72, y: 28 }, // Grand Est
    5: { x: 22, y: 33 }, // Bretagne
    6: { x: 34, y: 38 }, // Pays de la Loire
    7: { x: 48, y: 39 }, // Centre-Val de Loire
    8: { x: 68, y: 43 }, // Bourgogne-Franche-Comté
    9: { x: 39, y: 59 }, // Nouvelle-Aquitaine
    10: { x: 67, y: 58 }, // Auvergne-Rhône-Alpes
    11: { x: 50, y: 75 }, // Occitanie
    12: { x: 78, y: 74 }, // Provence-Alpes-Côte d'Azur
    13: { x: 89, y: 88 }, // Corse
  };

  function showToast(message, tone = "info") {
    toast.textContent = message;
    toast.classList.add("visible");
    toast.dataset.tone = tone;
    clearTimeout(toastTimer);
    toastTimer = setTimeout(() => toast.classList.remove("visible"), 4000);
  }

  function updateTimestamp() {
    if (!lastUpdatedLabel) {
      return;
    }

    const now = new Date();
    const formatted = now.toLocaleTimeString("fr-FR", {
      hour: "2-digit",
      minute: "2-digit",
      second: "2-digit",
    });
    lastUpdatedLabel.textContent = `Dernière mise à jour : ${formatted}`;
  }

  const regionCoordinates = new Map();

  function projectRegion(region) {
    if (regionCoordinates.has(region.id)) {
      return regionCoordinates.get(region.id);
    }

    const manual = REGION_PIN_POSITIONS[region.id];

    const definitionCoords =
      typeof region.x === "number" && typeof region.y === "number"
        ? { x: region.x, y: region.y }
        : null;

    const source = definitionCoords ?? manual;

    if (source && typeof source.x === "number" && typeof source.y === "number") {
      const normalized = {
        x: Math.min(Math.max(source.x, 0), 100) / 100,
        y: Math.min(Math.max(source.y, 0), 100) / 100,
      };
      regionCoordinates.set(region.id, normalized);
      return normalized;
    }
    return null;
  }

  function positionPin(pinElement, region) {
    if (!mapContainer || !pinElement) {
      return;
    }

    const coords = projectRegion(region);
    if (!coords) {
      return;
    }

    const image = mapContainer.querySelector(".static-map__image");
    if (!image) {
      return;
    }

    const containerRect = mapContainer.getBoundingClientRect();
    const imageRect = image.getBoundingClientRect();

    const pixelLeft = imageRect.left - containerRect.left + coords.x * imageRect.width;
    const pixelTop = imageRect.top - containerRect.top + coords.y * imageRect.height;

    const leftPercent = (pixelLeft / containerRect.width) * 100;
    const topPercent = (pixelTop / containerRect.height) * 100;

    const clampedLeft = Math.min(Math.max(leftPercent, 0), 100);
    const clampedTop = Math.min(Math.max(topPercent, 0), 100);

    pinElement.style.setProperty("--pin-left", `${clampedLeft.toFixed(2)}%`);
    pinElement.style.setProperty("--pin-top", `${clampedTop.toFixed(2)}%`);
  }

  function ensureRegionListItem(region) {
    if (!regionList) {
      return null;
    }

    let item = regionList.querySelector(`[data-region-id="${region.id}"]`);
    if (item) {
      return item;
    }

    item = document.createElement("li");
    item.className = "region-item";
    item.dataset.regionId = String(region.id);

    const info = document.createElement("div");
    info.className = "region-item__info";

    const title = document.createElement("h3");
    title.textContent = region.name;
    info.appendChild(title);

    const subtitle = document.createElement("small");
    subtitle.textContent = `Coil #${region.coil}`;
    info.appendChild(subtitle);

    const statusPill = document.createElement("span");
    statusPill.className = "badge status-pill";
    statusPill.textContent = "—";

    const actionBtn = document.createElement("button");
    actionBtn.className = "icon-btn region-action";
    actionBtn.type = "button";
    actionBtn.textContent = "Allumer";
    actionBtn.addEventListener("click", () => handleToggle(region.id));

    item.appendChild(info);
    item.appendChild(statusPill);
    item.appendChild(actionBtn);

    regionList.appendChild(item);
    return item;
  }

  function ensureRegionPin(region) {
    if (!mapContainer) {
      return null;
    }

    if (regionPins.has(region.id)) {
      return regionPins.get(region.id);
    }

    const coords = projectRegion(region);
    if (!coords) {
      return null;
    }

    const pin = document.createElement("button");
    pin.type = "button";
    pin.className = "map-pin";
    pin.dataset.regionId = String(region.id);
    pin.setAttribute("aria-label", region.name);
    pin.title = region.name;
    pin.innerHTML = '<span class="map-pin__pulse"></span><span class="map-pin__dot"></span>';
    pin.addEventListener("click", () => handleToggle(region.id));

    mapContainer.appendChild(pin);
    regionPins.set(region.id, pin);
    positionPin(pin, region);
    return pin;
  }

  function updateRegionUI(regionId) {
    const region = stateCache.get(regionId);
    if (!region) {
      return;
    }

    const item = ensureRegionListItem(region);
  const pin = ensureRegionPin(region);

    if (item) {
      const actionBtn = item.querySelector(".region-action");
      const statusPill = item.querySelector(".status-pill");

      item.classList.toggle("active", region.state);

      if (statusPill) {
        statusPill.textContent = region.state ? "LED allumée" : "LED éteinte";
        statusPill.classList.toggle("badge--on", region.state);
      }

      if (actionBtn) {
        actionBtn.textContent = region.state ? "Éteindre" : "Allumer";
      }
    }

    if (pin) {
      pin.classList.toggle("is-active", region.state);
      positionPin(pin, region);
    }
  }

  async function fetchStates() {
    setConnectionStatus("warning", "Synchronisation en cours...");

    try {
      const response = await fetch("/api/regions", { cache: "no-store" });
      if (!response.ok) {
        throw new Error("Impossible de lire l'état des régions");
      }

      const payload = await response.json();
      payload.forEach((entry) => {
        const current = stateCache.get(entry.id) ?? {};
        stateCache.set(entry.id, { ...current, ...entry });
        updateRegionUI(entry.id);
      });

      setConnectionStatus("ok", "Connecté au contrôleur");
      updateTimestamp();
    } catch (error) {
      console.error(error);
      setConnectionStatus("error", "Connexion perdue");
      showToast("Erreur de communication Modbus", "error");
      throw error;
    }
  }

  async function setRegionState(regionId, nextState) {
    const region = stateCache.get(regionId);
    if (!region) {
      return;
    }

    setConnectionStatus("warning", "Écriture en cours...");

    try {
      const response = await fetch(`/api/regions/${regionId}`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ state: nextState }),
      });

      if (!response.ok) {
        const text = await response.text();
        throw new Error(text || "Échec de l'écriture Modbus");
      }

      const payload = await response.json();
      stateCache.set(regionId, { ...region, ...payload });
      updateRegionUI(regionId);
      setConnectionStatus("ok", "Action réussie");
      updateTimestamp();
    } catch (error) {
      console.error(error);
      setConnectionStatus("error", "Erreur lors de l'écriture");
      showToast("Impossible de modifier la LED", "error");
      throw error;
    }
  }

  function handleToggle(regionId) {
    const region = stateCache.get(regionId);
    if (!region) {
      return;
    }
    setRegionState(regionId, !region.state).catch(() => undefined);
  }

  async function setAllRegions(nextState) {
    const buttons = [allOnBtn, allOffBtn];
    buttons.forEach((btn) => btn?.setAttribute("disabled", "true"));

    setConnectionStatus("warning", nextState ? "Allumage en cours..." : "Extinction en cours...");

    try {
      const response = await fetch("/api/regions/all", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ state: nextState }),
      });

      if (!response.ok) {
        const text = await response.text();
        throw new Error(text || "Échec de la mise à jour globale");
      }

      const payload = await response.json();
      payload.forEach((entry) => {
        const current = stateCache.get(entry.id) ?? {};
        stateCache.set(entry.id, { ...current, ...entry });
        updateRegionUI(entry.id);
      });

      setConnectionStatus("ok", nextState ? "Toutes les LED sont allumées" : "Toutes les LED sont éteintes");
      updateTimestamp();
      showToast(nextState ? "Toutes les LED ont été allumées" : "Toutes les LED ont été éteintes", "info");
    } catch (error) {
      console.error(error);
      setConnectionStatus("error", "Erreur lors de l'écriture");
      showToast("Impossible de mettre à jour toutes les LED", "error");
      throw error;
    } finally {
      buttons.forEach((btn) => btn?.removeAttribute("disabled"));
    }
  }

  function repositionPins() {
    if (!mapContainer) {
      return;
    }

    regionPins.forEach((pin, id) => {
      const region = stateCache.get(id);
      if (region) {
        positionPin(pin, region);
      }
    });
  }

  if (mapContainer) {
    const mapImage = mapContainer.querySelector(".static-map__image");
    if (mapImage && !mapImage.complete) {
      mapImage.addEventListener("load", () => repositionPins());
    }

    window.addEventListener("resize", () => repositionPins());
  }

  function initializeUI() {
    stateCache.forEach((_region, id) => {
      updateRegionUI(id);
    });

    repositionPins();
  }

  initializeUI();

  if (refreshBtn) {
    refreshBtn.addEventListener("click", () => {
      void fetchStates().catch(() => undefined);
    });
  }

  if (allOnBtn) {
    allOnBtn.addEventListener("click", () => {
      void setAllRegions(true).catch(() => undefined);
    });
  }

  if (allOffBtn) {
    allOffBtn.addEventListener("click", () => {
      void setAllRegions(false).catch(() => undefined);
    });
  }

  const pollInterval = Math.max(Number(appData.pollInterval) || 2000, 1000);
  setInterval(() => {
    void fetchStates().catch(() => undefined);
  }, pollInterval);

  void fetchStates().catch(() => undefined);
})();
