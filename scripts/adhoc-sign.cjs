// An ad-hoc signature over the whole bundle when no signing identity is present.
//
// Electron ships its own signed binaries; without this the bundle's seal would not match its
// Info.plist and `codesign --verify` would fail, which is the difference between "an app from an
// unidentified developer" and "the app is damaged".
const { execFileSync } = require('node:child_process');
const path = require('node:path');

function verifies(appPath) {
  try {
    execFileSync('codesign', ['--verify', '--deep', '--strict', appPath], { stdio: 'ignore' });
    return true;
  } catch {
    return false;
  }
}

exports.default = async function adhocSign(context) {
  if (context.electronPlatformName !== 'darwin') return;
  const appPath = path.join(context.appOutDir, `${context.packager.appInfo.productFilename}.app`);
  // A real identity has signed the app already; do not replace its signature.
  if (verifies(appPath)) return;
  // No `--options runtime`: the hardened runtime belongs with a Developer ID, which signs every
  // nested binary with the entitlements in electron/entitlements.mac.plist. An ad-hoc signature
  // with the runtime flag does not launch at all: dyld refuses the bundled framework, because the
  // app and the framework carry different Team IDs.
  execFileSync('codesign', ['--force', '--deep', '--sign', '-', '--timestamp=none', appPath], { stdio: 'inherit' });
  if (!verifies(appPath)) throw new Error(`The ad-hoc signature of ${appPath} does not verify`);
};
