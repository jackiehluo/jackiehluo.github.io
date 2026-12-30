let spotifyApi = null;

function loadSpotifyApi() {
  if (!spotifyApi) {
    spotifyApi = new Promise((resolve) => {
      window.onSpotifyIframeApiReady = resolve;
    });
    const script = document.createElement("script");
    script.src = "https://open.spotify.com/embed/iframe-api/v1";
    script.async = true;
    document.head.appendChild(script);
  }
  return spotifyApi;
}

async function swapInSpotify(track) {
  track.classList.add("loading");
  const api = await loadSpotifyApi();
  const holder = document.createElement("div");
  track.replaceWith(holder);
  api.createController(
    holder,
    { uri: `spotify:track:${track.dataset.track}`, width: "100%", height: 80, theme: "dark" },
    (controller) => {
      controller.iframeElement.classList.add("track-embed");
      controller.addListener("ready", () => controller.play());
    },
  );
}

document.querySelectorAll(".track[data-track]").forEach((track) => {
  track.addEventListener("pointerenter", loadSpotifyApi, { once: true });
  track.querySelector(".play").addEventListener("click", () => swapInSpotify(track), { once: true });
});
