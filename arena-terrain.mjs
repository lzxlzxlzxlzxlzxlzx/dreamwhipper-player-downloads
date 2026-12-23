// A pending request keeps its handlers, even on a very slow connection.
// The caller draws the solid fallback without awaiting this promise.
const pending = new Map();

export function loadTerrain(src = 'assets/grass-arena-v1.png', makeImage = () => new Image()) {
  if (pending.has(src)) return pending.get(src);

  const request = new Promise(resolve => {
    function attempt(retries) {
      const image = makeImage();
      function finish(ok) {
        image.onload = image.onerror = null;
        if (ok) resolve(image);
        else if (retries < 2) setTimeout(() => attempt(retries + 1), 500 * 2 ** retries);
        else resolve(null);
      }
      image.onload = () => finish(image.naturalWidth > 0 && image.naturalHeight > 0);
      image.onerror = () => finish(false);
      image.src = src;
    }
    attempt(0);
  }).finally(() => pending.delete(src));

  pending.set(src, request);
  return request;
}
