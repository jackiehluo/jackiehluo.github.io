let current = null;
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
  stop(track);
  const api = await loadSpotifyApi();
  const holder = document.createElement("div");
  track.replaceWith(holder);
  api.createController(
    holder,
    { uri: `spotify:track:${track.dataset.track}`, width: "100%", height: 80 },
    (controller) => {
      controller.iframeElement.classList.add("track-embed");
      controller.addListener("ready", () => controller.play());
    },
  );
}

function stop(track) {
  track.classList.remove("playing");
  track.audio?.pause();
}

function play(track) {
  if (!track.audio) {
    track.audio = new Audio(track.dataset.preview);
    track.audio.addEventListener("timeupdate", () => {
      const { currentTime, duration } = track.audio;
      track.style.setProperty("--progress", duration ? currentTime / duration : 0);
    });
    track.audio.addEventListener("ended", () => {
      stop(track);
      track.style.setProperty("--progress", 0);
    });
    track.audio.addEventListener("error", () => swapInSpotify(track));
  }
  if (current && current !== track) stop(current);
  current = track;
  track.classList.add("playing");
  track.audio.play().catch((error) => {
    if (error.name !== "AbortError") swapInSpotify(track);
  });
}

document.querySelectorAll(".track[data-track]").forEach((track) => {
  track.querySelector(".play").addEventListener("click", () => {
    if (!track.dataset.preview) return swapInSpotify(track);
    if (track.classList.contains("playing")) return stop(track);
    play(track);
  });
});
