(function () {
  'use strict';

  var GOOGLE_ADS_ID = 'AW-985068949';

  window.__kesherMeasurementMode = 'disabled';
  window.dataLayer = window.dataLayer || [];
  window.gtag = window.gtag || function () {
    window.dataLayer.push(arguments);
  };

  window.gtag('consent', 'default', {
    ad_storage: 'denied',
    analytics_storage: 'denied',
    ad_user_data: 'denied',
    ad_personalization: 'denied',
    wait_for_update: 500,
  });

  try {
    var storedConsent = window.localStorage.getItem('kesher_consent_v2');
    if (storedConsent === 'granted' || storedConsent === 'denied') {
      window.gtag('consent', 'update', {
        ad_storage: storedConsent,
        analytics_storage: storedConsent,
        ad_user_data: storedConsent,
        ad_personalization: storedConsent,
      });
    }
  } catch (_error) {
    // Local storage can be unavailable. The denied default remains authoritative.
  }

  var bootstrapScript = document.currentScript || document.querySelector('script[data-gtm-id]');
  var containerId = bootstrapScript && bootstrapScript.getAttribute('data-gtm-id');
  if (!containerId || containerId.indexOf('VITE_') === 0 || containerId === 'disabled') {
    return;
  }

  var injectScript = function (src) {
    var loaded = false;
    var loadNow = function () {
      if (loaded) return;
      loaded = true;
      var s = document.createElement('script');
      s.async = true;
      s.src = src;
      document.head.appendChild(s);
    };

    var scheduleLoad = function () {
      if (typeof window.requestIdleCallback === 'function') {
        window.requestIdleCallback(loadNow, { timeout: 2500 });
      } else {
        window.setTimeout(loadNow, 1500);
      }
    };

    if (document.readyState === 'complete') {
      scheduleLoad();
    } else {
      window.addEventListener('load', scheduleLoad, { once: true });
    }
    ['pointerdown', 'keydown', 'scroll'].forEach(function (evt) {
      window.addEventListener(evt, loadNow, { once: true, passive: true });
    });
  };

  if (/^GTM-[A-Z0-9]+$/i.test(containerId)) {
    window.__kesherMeasurementMode = 'gtm';
    window.dataLayer.push({
      'gtm.start': new Date().getTime(),
      event: 'gtm.js',
    });

    injectScript('https://www.googletagmanager.com/gtm.js?id=' + encodeURIComponent(containerId));
    return;
  }

  if (/^G-[A-Z0-9]+$/i.test(containerId)) {
    window.__kesherMeasurementMode = 'ga4';
    window.gtag('js', new Date());
    window.gtag('config', containerId);
    window.gtag('config', GOOGLE_ADS_ID);

    injectScript('https://www.googletagmanager.com/gtag/js?id=' + encodeURIComponent(containerId));
  }
})();
