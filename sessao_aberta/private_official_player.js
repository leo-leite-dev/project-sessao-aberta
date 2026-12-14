/* Componente futuro de homologação privada. Não é carregado pela prévia offline. */
(function (root, factory) {
  const api = factory();
  if (typeof module === "object" && module.exports) {
    module.exports = api;
  } else {
    root.SessaoAbertaOfficialPlayer = api;
  }
})(globalThis, function () {
  "use strict";

  const DEFAULT_CONFIG = Object.freeze({
    enabled: false,
    privatePilotAuthorized: false,
  });

  const YOUTUBE_VIDEO_ID = /^[A-Za-z0-9_-]{11}$/;

  function mountOfficialPlayer({
    button,
    container,
    videoId,
    eligible,
    publicUpload,
    config = DEFAULT_CONFIG,
    documentRef = globalThis.document,
  }) {
    if (!button || !container || !documentRef) {
      throw new TypeError("Botão, contêiner e documento são obrigatórios.");
    }
    if (
      config.enabled !== true ||
      config.privatePilotAuthorized !== true ||
      eligible !== true ||
      publicUpload !== true ||
      !YOUTUBE_VIDEO_ID.test(String(videoId))
    ) {
      button.disabled = true;
      return () => {};
    }

    const onClick = (event) => {
      // Impede disparo programático e mantém a navegação sob ação da pessoa.
      if (!event.isTrusted || container.querySelector("iframe")) return;
      const iframe = documentRef.createElement("iframe");
      iframe.title = "Player oficial do YouTube";
      iframe.src = `https://www.youtube.com/embed/${videoId}?controls=1&autoplay=0`;
      iframe.referrerPolicy = "strict-origin-when-cross-origin";
      iframe.allow = "accelerometer; encrypted-media; gyroscope; picture-in-picture";
      iframe.allowFullscreen = true;
      container.replaceChildren(iframe);
    };

    button.disabled = false;
    button.addEventListener("click", onClick);
    return () => {
      button.removeEventListener("click", onClick);
      container.replaceChildren();
    };
  }

  return { DEFAULT_CONFIG, mountOfficialPlayer };
});
