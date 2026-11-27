const express = require('express');

const {
    mqttStatus,
    relayChannel,
    relayAll,
    fanLevel,
    motion,
    syncProfile,
} = require('../controllers/mqtt');

const router = express.Router();

router.get(
    '/status',
    mqttStatus,
);

router.post(
    '/relay/channel',
    relayChannel,
);

router.post(
    '/relay/all',
    relayAll,
);

router.post(
    '/fan/level',
    fanLevel,
);

router.post(
    '/profile/:deviceId/sync',
    syncProfile,
);

router.post(
    '/motion/:deviceId',
    motion
);

module.exports = router;