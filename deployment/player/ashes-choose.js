// Asks where you want to play, then sends you to that device's own screen.
//
// Every "play" link on the Ashes page used to go straight to the browser player, which wants a
// desktop-class browser and a keyboard. People arriving from a phone -- which is where the reel
// sends them -- landed on a player that was not for their device and left. The three answers are
// genuinely different products:
//
//   Android  -> Micky's Games, our own app, which opens the hosted Ashes player.
//   iPhone   -> the demand-loaded standalone player; Home Screen is optional.
//   PC / Mac -> the browser player (?device=pc).
//
// The answer is carried in the link, so choosing "iPhone" shows the iPhone screen even from a
// laptop: what someone picked beats what their user agent says.
//
// Say as little as possible here. Nobody reads a dialog -- a badge, a name and one line each.
//
// Progressive: if this script never runs, the links still open the browser player.
(function () {
  'use strict';

  var PLAY = '/ashes/play/';
  var APP = '/mobile/#download';
  var releasePromise = fetch('/ashes/release.json', {cache:'no-store'})
    .then(function(r){return r.ok?r.json():null;}).catch(function(){return null;});

  // A coarse pointer means a touchscreen. The app is built for Android only, so an iPhone is
  // told the truth rather than handed an APK it cannot install.
  function device() {
    var ua = navigator.userAgent || '';
    if (/Android/i.test(ua)) return 'android';
    if (/iPhone|iPad|iPod/i.test(ua)) return 'ios';
    // iPadOS reports itself as a Mac; a Mac with a touchscreen does not exist.
    if (/Macintosh/.test(ua) && navigator.maxTouchPoints > 1) return 'ios';
    return matchMedia('(pointer:coarse)').matches ? 'touch' : 'desktop';
  }

  function option(badge, title, body, href) {
    var a = document.createElement('a');
    a.className = 'choose-option';
    a.href = href;
    var b = document.createElement('span');
    b.className = 'choose-badge';
    b.textContent = badge;
    var h = document.createElement('h3');
    h.textContent = title;
    var p = document.createElement('p');
    p.textContent = body;
    a.append(b, h, p);
    return a;
  }

  function build(release) {
    var kind = device();
    var ready = !!(release && release.mobilePlayer);
    var version = release ? '&v=' + encodeURIComponent(release.build) : '';

    var android = option('Android', 'Android phone',
      'Open it in Micky\u2019s Games.', APP);
    var iphone = option('iPhone', 'iPhone or iPad',
      ready ? 'Play in Safari with touch controls.' : 'Coming soon \u2014 a smaller build is on the way.',
      PLAY + '?device=ios' + version);
    if(!ready) iphone.classList.add('choose-soon');
    var computer = option('Computer', 'PC or Mac',
      'Plays in this browser. Nothing to install.', PLAY + '?device=pc' + version);

    var options = document.createElement('div');
    options.className = 'choose-options';
    var order = kind === 'android' ? [android, iphone, computer]
      : kind === 'ios' ? (ready ? [iphone, android, computer] : [android, computer, iphone])
      : kind === 'touch' ? [android, iphone, computer]
      : [computer, iphone, android];
    order[0].className = 'choose-option primary';
    options.append(order[0], order[1], order[2]);

    var dialog = document.createElement('dialog');
    dialog.id = 'choose-dialog';
    var card = document.createElement('div');
    card.className = 'choose-card';

    var h2 = document.createElement('h2');
    h2.textContent = 'Where are you playing?';

    var close = document.createElement('button');
    close.type = 'button';
    close.className = 'choose-close';
    close.textContent = 'Not now';
    close.onclick = function () { dialog.close(); };

    card.append(h2, options, close);
    dialog.append(card);
    document.body.append(dialog);
    return dialog;
  }

  var dialog = null;
  async function open() {
    if (!dialog) dialog = build(await releasePromise);
    if (typeof dialog.showModal === 'function') dialog.showModal();
    else location.href = PLAY;   // very old browser: just go
  }

  function hook() {
    // The platform cards further down the page already say which device they are for, so
    // they are marked data-direct and go straight through without asking again.
    var links = document.querySelectorAll('a[href="' + PLAY + '"]:not([data-direct])');
    for (var i = 0; i < links.length; i++) {
      links[i].addEventListener('click', function (e) {
        if (e.metaKey || e.ctrlKey || e.shiftKey || e.button) return;   // let people open it in a tab
        e.preventDefault();
        open();
      });
    }
  }

  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', hook);
  else hook();
})();
