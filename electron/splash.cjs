'use strict';

const path = require('node:path');

const SPLASH_WIDTH = 360;
const SPLASH_HEIGHT = 240;

function splashOptions(display) {
  const area = display.workArea;
  return {
    width: SPLASH_WIDTH,
    height: SPLASH_HEIGHT,
    x: Math.round(area.x + (area.width - SPLASH_WIDTH) / 2),
    y: Math.round(area.y + (area.height - SPLASH_HEIGHT) / 2),
    frame: false,
    transparent: true,
    resizable: false,
    maximizable: false,
    minimizable: false,
    alwaysOnTop: true,
    skipTaskbar: true,
    show: false,
    backgroundColor: '#00000000',
  };
}

function splashPath() {
  return path.join(__dirname, 'splash.html');
}

module.exports = { SPLASH_WIDTH, SPLASH_HEIGHT, splashOptions, splashPath };
