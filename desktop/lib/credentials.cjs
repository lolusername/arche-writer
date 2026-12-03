'use strict';

const {configured} = require('./security.cjs');

async function connectAndRemember({fields, vault, connect, saved}) {
  let connected = false;
  try {
    const credentials = await vault.save(fields, async incoming => {
      // Restore is separate. A partial key update must preserve other active session keys.
      await connect(incoming);
      connected = true;
    });
    return {available: true, saved: configured(credentials), connected: true, remembered: true, message: ''};
  } catch (error) {
    if (!connected) throw error;
    return {available: false, saved, connected: true, remembered: false,
      message: 'Connected for this session, but the key could not be remembered. Previously saved keys are unchanged.'};
  }
}

module.exports = {connectAndRemember};
