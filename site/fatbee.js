const menu = document.querySelector('.menu');

document.addEventListener('click', event => {
  if (!menu.contains(event.target) || event.target.closest('a')) menu.open = false;
});
menu.addEventListener('focusout', event => {
  if (!menu.contains(event.relatedTarget)) menu.open = false;
});
menu.addEventListener('keydown', event => {
  if (event.key === 'Escape') {
    menu.open = false;
    menu.querySelector('summary').focus();
  }
});

const film = document.querySelector('dialog');
const video = film.querySelector('video');
const watch = document.querySelector('.watch');

// Keep the direct MP4 link for browsers without a native dialog.
if (film.showModal) {
  watch.addEventListener('click', event => {
    if (event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) return;
    event.preventDefault();
    film.showModal();
    video.play().catch(() => {
      // Playback may require an explicit press on the native play control.
      if (video.error) film.querySelector('.fallback').hidden = false;
    });
  });
  video.querySelector('source').addEventListener('error', () => {
    film.querySelector('.fallback').hidden = false;
  });
  film.querySelector('button').addEventListener('click', () => film.close());
  film.addEventListener('click', event => {
    if (event.target === film) film.close();
  });
  film.addEventListener('close', () => {
    video.pause();
    video.currentTime = 0;
  });
}

const gallery = document.querySelector('.gallery');
const slides = gallery.querySelectorAll('figure');
const controls = gallery.querySelector('.gallery-controls');
const [previous, next] = controls.querySelectorAll('button');
let current = 0;

function changeSlide(step) {
  slides[current].hidden = true;
  current = (current + step + slides.length) % slides.length;
  slides[current].hidden = false;
  controls.querySelector('span').textContent = `${current + 1} / ${slides.length}`;
}

controls.hidden = false;
previous.addEventListener('click', () => changeSlide(-1));
next.addEventListener('click', () => changeSlide(1));
controls.addEventListener('keydown', event => {
  if (event.key === 'ArrowLeft') changeSlide(-1);
  if (event.key === 'ArrowRight') changeSlide(1);
});

let swipeStart;
gallery.addEventListener('pointerdown', event => {
  if (event.pointerType === 'touch' && event.isPrimary && !event.target.closest('button')) {
    swipeStart = event.clientX;
  }
});
gallery.addEventListener('pointercancel', () => { swipeStart = undefined; });
gallery.addEventListener('pointerup', event => {
  if (swipeStart === undefined) return;
  const distance = event.clientX - swipeStart;
  if (Math.abs(distance) > 55) changeSlide(Math.sign(-distance));
  swipeStart = undefined;
});

const diagram = document.querySelector('.diagram');
const hands = document.querySelector('.hands');
hands.hidden = false;
for (const button of hands.querySelectorAll('button')) {
  button.addEventListener('click', () => {
    const hand = button.dataset.hand;
    diagram.dataset.hand = diagram.dataset.hand === hand ? '' : hand;
    for (const choice of hands.querySelectorAll('button')) {
      choice.setAttribute('aria-pressed', choice.dataset.hand === diagram.dataset.hand);
    }
  });
}
