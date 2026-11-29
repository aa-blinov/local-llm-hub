// The top strip of the window.
//
// macOS hides the system's title bar and the page draws that strip itself: the sidebar runs to
// the top edge of the window, the way it does in the system's own applications, and the strip
// above it drags the window (see the `data-shell` rules in frontend/src/app.css).
//
// What stays native is the part the system does best: the three traffic lights. They are drawn
// by macOS, 16 px from the left edge and centred in the strip, over the sidebar's empty top band.

const TITLEBAR_HEIGHT = 40;
const TRAFFIC_LIGHT_SIZE = 14;
const TRAFFIC_LIGHT_LEFT = 16;

/** The BrowserWindow options that hide the system's title bar. */
function titleBarOptions() {
  return {
    titleBarStyle: 'hidden',
    trafficLightPosition: {
      x: TRAFFIC_LIGHT_LEFT,
      y: Math.round((TITLEBAR_HEIGHT - TRAFFIC_LIGHT_SIZE) / 2),
    },
  };
}

module.exports = { TITLEBAR_HEIGHT, TRAFFIC_LIGHT_SIZE, TRAFFIC_LIGHT_LEFT, titleBarOptions };
