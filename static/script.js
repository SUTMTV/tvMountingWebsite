$(document).ready(function(){
  $("a").on('click', function(event) {
    if (this.hash !== "") {
      event.preventDefault();
      var hash = this.hash;
      $('body,html').animate({
      scrollTop: $(hash).offset().top
      }, 1200, function(){
      window.location.hash = hash;
     });
     } 
    });
});

setTimeout(function(){
    $("#loading").addClass("animated fadeOut");
    setTimeout(function(){
      $("#loading").removeClass("animated fadeOut");
      $("#loading").css("display","none");
    },800);
},1450);

// help services button work
window.addEventListener('DOMContentLoaded', () => {
    const servicesDialog = document.getElementById('services-overlay');
    const servicesButtons = Array.from(document.querySelectorAll('[data-services-open]'));
    const servicesCloseButton = document.querySelector('[data-services-close]');

    if (servicesDialog && servicesButtons.length && servicesCloseButton) {
      let activeServicesButton;

      servicesButtons.forEach((button) => {
        button.addEventListener('click', () => {
          activeServicesButton = button;
          button.setAttribute('aria-expanded', 'true');
          servicesDialog.showModal();
          servicesCloseButton.focus();
        });
      });

      const closeServicesDialog = () => {
        if (servicesDialog.open) servicesDialog.close();
      };

      servicesCloseButton.addEventListener('click', closeServicesDialog);
      servicesDialog.addEventListener('click', (event) => {
        if (event.target === servicesDialog) closeServicesDialog();
      });
      servicesDialog.addEventListener('close', () => {
        servicesButtons.forEach((button) => button.setAttribute('aria-expanded', 'false'));
        if (activeServicesButton) activeServicesButton.focus();
      });
    }

    const carousel = document.getElementById('hero-slides');
    if (carousel) {
      const slides = Array.from(carousel.querySelectorAll('.hero-slide'));
      const indicators = Array.from(document.querySelectorAll('[data-hero-slide]'));
      const previousButton = document.querySelector('[data-hero-previous]');
      const nextButton = document.querySelector('[data-hero-next]');
      const controls = document.querySelector('.hero-controls');
      const currentLabel = document.querySelector('[data-hero-current]');
      const totalLabel = document.querySelector('[data-hero-total]');
      const reducedMotion = window.matchMedia('(prefers-reduced-motion: reduce)');
      const interval = 4000;
      const pad = (n) => String(n).padStart(2, '0');
      let activeIndex = 0;
      let timer;

      controls.style.setProperty('--hero-interval', interval + 'ms');
      if (totalLabel) totalLabel.textContent = pad(slides.length);

      const showSlide = (index) => {
        activeIndex = (index + slides.length) % slides.length;
        slides.forEach((slide, slideIndex) => {
          const isActive = slideIndex === activeIndex;
          slide.classList.toggle('is-active', isActive);
          slide.setAttribute('aria-hidden', String(!isActive));
          const indicator = indicators[slideIndex];
          if (indicator) {
            indicator.classList.toggle('is-active', isActive);
            indicator.setAttribute('aria-pressed', String(isActive));
          }
        });
        if (currentLabel) currentLabel.textContent = pad(activeIndex + 1);
      };

      // restart the progress-bar fill on the active indicator
      const restartProgress = () => {
        controls.classList.remove('is-playing');
        void controls.offsetWidth;
        controls.classList.add('is-playing');
      };

      const stopAutoplay = () => {
        window.clearInterval(timer);
        controls.classList.remove('is-playing');
      };
      const startAutoplay = () => {
        stopAutoplay();
        if (!reducedMotion.matches && !document.hidden) {
          restartProgress();
          timer = window.setInterval(() => {
            showSlide(activeIndex + 1);
            restartProgress();
          }, interval);
        }
      };

      previousButton.addEventListener('click', () => {
        showSlide(activeIndex - 1);
        startAutoplay();
      });
      nextButton.addEventListener('click', () => {
        showSlide(activeIndex + 1);
        startAutoplay();
      });
      indicators.forEach((indicator) => {
        indicator.addEventListener('click', () => {
          showSlide(Number(indicator.dataset.heroSlide));
          startAutoplay();
        });
      });

      controls.addEventListener('mouseenter', stopAutoplay);
      controls.addEventListener('mouseleave', startAutoplay);
      controls.addEventListener('focusin', stopAutoplay);
      controls.addEventListener('focusout', (event) => {
        if (!controls.contains(event.relatedTarget)) startAutoplay();
      });
      document.addEventListener('visibilitychange', startAutoplay);
      reducedMotion.addEventListener('change', startAutoplay);
      showSlide(activeIndex);
      startAutoplay();
    }

    const installVideos = Array.from(document.querySelectorAll('video'));
    installVideos.forEach((video) => {
      video.defaultMuted = true;
      video.muted = true;
      video.playsInline = true;
      video.setAttribute('muted', '');
      video.setAttribute('playsinline', '');
      video.setAttribute('webkit-playsinline', '');

      const tryPlay = () => {
        video.defaultMuted = true;
        video.muted = true;
        const playAttempt = video.play();
        if (playAttempt && typeof playAttempt.catch === 'function') {
          playAttempt.catch(() => {
            video.controls = true;
          });
        }
      };

      let lastToggleAt = 0;
      const togglePlayback = (event) => {
        const now = Date.now();
        if (now - lastToggleAt < 350) return;
        lastToggleAt = now;
        if (event && event.target && event.target !== video && event.currentTarget === video) return;
        if (video.paused) {
          tryPlay();
        } else if (!video.controls) {
          video.pause();
        }
      };

      video.addEventListener('click', togglePlayback);
      video.addEventListener('touchend', togglePlayback);
      const wrapper = video.closest('.video-showcase') || video.parentElement;
      if (wrapper && wrapper !== video) {
        wrapper.addEventListener('click', (event) => {
          if (event.target === video || video.contains(event.target)) return;
          togglePlayback(event);
        });
        wrapper.addEventListener('touchend', (event) => {
          if (event.target === video || video.contains(event.target)) return;
          togglePlayback(event);
        });
      }

      tryPlay();
      if ('IntersectionObserver' in window) {
        const observer = new IntersectionObserver((entries) => {
          entries.forEach((entry) => {
            if (entry.isIntersecting) tryPlay();
          });
        }, { threshold: 0.2 });
        observer.observe(video);
      }
    });

    if (window.location.hash === '#services') {
      const servicesSection = document.getElementById('services');
      if (servicesSection) {
        // Small delay ensures the page layout is fully rendered before scrolling
        setTimeout(() => {
          servicesSection.scrollIntoView({ behavior: 'smooth' });
        }, 100);
      }
    }

    const beforeAfterStages = Array.from(document.querySelectorAll('[data-ba-slider]'));
    beforeAfterStages.forEach((stage) => {
      const handle = stage.querySelector('[data-ba-handle]');
      if (!handle) return;

      let position = 50;
      let dragging = false;

      const clamp = (value) => Math.max(0, Math.min(100, value));

      const setPosition = (value) => {
        position = clamp(value);
        stage.style.setProperty('--ba-pos', position + '%');
        handle.setAttribute('aria-valuenow', String(Math.round(position)));
      };

      const positionFromClientX = (clientX) => {
        const rect = stage.getBoundingClientRect();
        if (!rect.width) return position;
        return ((clientX - rect.left) / rect.width) * 100;
      };

      const startDrag = (event) => {
        dragging = true;
        stage.classList.add('is-dragging');
        if (event.pointerId != null && stage.setPointerCapture) {
          try { stage.setPointerCapture(event.pointerId); } catch (err) { /* ignore */ }
        }
        const clientX = event.clientX != null ? event.clientX : (event.touches && event.touches[0] ? event.touches[0].clientX : null);
        if (clientX != null) setPosition(positionFromClientX(clientX));
        if (event.cancelable) event.preventDefault();
      };

      const moveDrag = (event) => {
        if (!dragging) return;
        const clientX = event.clientX != null ? event.clientX : (event.touches && event.touches[0] ? event.touches[0].clientX : null);
        if (clientX != null) setPosition(positionFromClientX(clientX));
        if (event.cancelable) event.preventDefault();
      };

      const endDrag = (event) => {
        if (!dragging) return;
        dragging = false;
        stage.classList.remove('is-dragging');
        if (event && event.pointerId != null && stage.releasePointerCapture) {
          try { stage.releasePointerCapture(event.pointerId); } catch (err) { /* ignore */ }
        }
      };

      stage.addEventListener('pointerdown', startDrag);
      stage.addEventListener('pointermove', moveDrag);
      stage.addEventListener('pointerup', endDrag);
      stage.addEventListener('pointercancel', endDrag);
      stage.addEventListener('lostpointercapture', endDrag);

      // iPhone Safari: keep the wipe tracking the finger even if pointer events lag.
      stage.addEventListener('touchstart', startDrag, { passive: false });
      stage.addEventListener('touchmove', moveDrag, { passive: false });
      stage.addEventListener('touchend', endDrag);
      stage.addEventListener('touchcancel', endDrag);

      handle.addEventListener('keydown', (event) => {
        let next = position;
        if (event.key === 'ArrowLeft' || event.key === 'ArrowDown') next = position - 2;
        else if (event.key === 'ArrowRight' || event.key === 'ArrowUp') next = position + 2;
        else if (event.key === 'Home') next = 0;
        else if (event.key === 'End') next = 100;
        else if (event.key === 'PageDown') next = position - 10;
        else if (event.key === 'PageUp') next = position + 10;
        else return;
        event.preventDefault();
        setPosition(next);
      });

      setPosition(50);
    });
  });
