/* chmod, in plain words: read a mode and say what it allows. */
(function () {
  'use strict';

  var modeInput = document.getElementById('mode');
  var statusEl = document.getElementById('status');
  var symbolicEl = document.getElementById('symbolic');
  var rightsBody = document.getElementById('rights-body');
  var notesEl = document.getElementById('notes');
  var commandEl = document.getElementById('command');
  var matrix = document.getElementById('matrix');
  var presets = document.getElementById('presets');
  var typeButtons = document.querySelectorAll('.type');

  var CLASS_NAMES = ['you', 'your group', 'everyone else'];
  var BITS = [
    [0o400, 0o200, 0o100],
    [0o040, 0o020, 0o010],
    [0o004, 0o002, 0o001]
  ];
  var SPECIAL = { setuid: 0o4000, setgid: 0o2000, sticky: 0o1000 };

  var state = { mode: 0o755, isDir: false };

  function symbolic(mode, isDir) {
    var text = isDir ? 'd' : '-';
    var specials = [
      [0o4000, 's', 'S'],
      [0o2000, 's', 'S'],
      [0o1000, 't', 'T']
    ];
    for (var i = 0; i < 3; i++) {
      text += (mode & BITS[i][0]) ? 'r' : '-';
      text += (mode & BITS[i][1]) ? 'w' : '-';
      var special = specials[i][0];
      var execute = BITS[i][2];
      if (mode & special) text += (mode & execute) ? specials[i][1] : specials[i][2];
      else text += (mode & execute) ? 'x' : '-';
    }
    return text;
  }

  function octal(mode) {
    return (mode & 0o7777).toString(8).padStart(4, '0');
  }

  function parseInput(text) {
    var value = String(text || '').trim();
    if (!value) throw new Error('Type a permission, for example 755 or rwxr-xr-x.');

    if (/^[0-7]{3,4}$/.test(value)) {
      var mode = parseInt(value, 8);
      return { mode: mode, isDir: false };
    }

    var letters = value;
    var isDir = false;
    if (letters.length === 10) {
      isDir = letters.charAt(0) === 'd';
      letters = letters.slice(1);
    }
    if (!/^[rwxsStT-]{9}$/.test(letters)) {
      throw new Error('That is not a permission. Try 755, or rwxr-xr-x.');
    }

    var parsed = 0;
    for (var i = 0; i < 3; i++) {
      var chunk = letters.slice(i * 3, i * 3 + 3);
      if (chunk.charAt(0) === 'r') parsed |= BITS[i][0];
      if (chunk.charAt(1) === 'w') parsed |= BITS[i][1];
      var last = chunk.charAt(2);
      if (last === 'x') parsed |= BITS[i][2];
      if (last === 's') { parsed |= BITS[i][2]; parsed |= (i === 0 ? 0o4000 : 0o2000); }
      if (last === 'S') { parsed |= (i === 0 ? 0o4000 : 0o2000); }
      if (last === 't') { parsed |= BITS[i][2]; parsed |= 0o1000; }
      if (last === 'T') { parsed |= 0o1000; }
    }
    return { mode: parsed, isDir: isDir };
  }

  function canList(mode, index) {
    var can = [];
    if (mode & BITS[index][0]) can.push('read');
    if (mode & BITS[index][1]) can.push('change');
    if (mode & BITS[index][2]) can.push(index === 2 ? 'run' : 'run');
    return can;
  }

  function notesFor(mode, isDir) {
    var notes = [];
    var otherWrite = mode & 0o002;
    var otherRead = mode & 0o004;
    var sticky = mode & 0o1000;

    if (mode & 0o4000) {
      notes.push({ kind: 'warn', text: 'setuid: when it runs, it runs with the permissions of the file owner, not the person who started it.' });
    }
    if (mode & 0o2000) {
      notes.push({ kind: 'warn', text: isDir
        ? 'setgid on a folder: new files inside inherit the folder\'s group instead of the maker\'s.'
        : 'setgid: it runs with the file\'s group.' });
    }
    if (otherWrite && isDir && !sticky) {
      notes.push({ kind: 'warn', text: 'Everyone can add and delete files in this folder. That is almost never what you want for anything you care about.' });
    } else if (otherWrite && isDir && sticky) {
      notes.push({ kind: 'good', text: 'A shared folder with the sticky bit: anyone can add files, but only the owner can delete their own. This is how /tmp works.' });
    } else if (otherWrite) {
      notes.push({ kind: 'warn', text: 'Everyone on the machine can change this file. If it is a script or a config file, someone else can decide what it does.' });
    }

    if (mode === 0o777) {
      notes.push({ kind: 'warn', text: '777 is the classic mistake: everybody can read, change and run it. Almost nothing needs that.' });
    } else if (mode === 0o644) {
      notes.push({ kind: 'good', text: 'The usual mode for a normal file: you can change it, everyone can read it.' });
    } else if (mode === 0o755) {
      notes.push({ kind: 'good', text: isDir
        ? 'The usual mode for a folder: you can change it, everyone can look inside and open what is there.'
        : 'The usual mode for a script: you can change it, everyone can read and run it.' });
    } else if (mode === 0o600) {
      notes.push({ kind: 'good', text: 'Only you can read or change it. The right mode for private keys and anything with a password in it.' });
    }

    if (!(mode & 0o400)) notes.push({ kind: 'warn', text: 'You cannot even read it yourself. That is rarely intended.' });
    if (isDir && !(mode & 0o100)) notes.push({ kind: 'warn', text: 'A folder without run permission cannot be opened, even if it can be read.' });
    if (mode & 0o004 && mode & 0o002 && !isDir && (mode & 0o400)) {
      /* already covered by the world-writable note */
    }
    return notes;
  }

  function render() {
    var mode = state.mode;
    var isDir = state.isDir;

    symbolicEl.innerHTML = '';
    symbolicEl.appendChild(document.createTextNode(symbolic(mode, isDir)));
    var octalEl = document.createElement('span');
    octalEl.className = 'octal';
    octalEl.textContent = octal(mode);
    symbolicEl.appendChild(octalEl);

    rightsBody.innerHTML = CLASS_NAMES.map(function (name, index) {
      var bits = symbolic(mode, isDir).slice(1 + index * 3, 4 + index * 3);
      var can = canList(mode, index);
      return '<tr><td>' + name + '</td><td>' + bits + '</td><td>' +
        (can.length ? can.join(', ') : 'nothing') + '</td></tr>';
    }).join('');

    notesEl.innerHTML = notesFor(mode, isDir).map(function (note) {
      return '<li class="' + note.kind + '">' + note.text + '</li>';
    }).join('');

    commandEl.textContent = 'chmod ' + (mode & 0o7777 ? (mode & 0o7777).toString(8) : '000') + (isDir ? ' folder' : ' file');

    /* keep the boxes and the special switches in step with the mode */
    Array.prototype.forEach.call(matrix.querySelectorAll('input[data-bit]'), function (box) {
      var index = Number(box.getAttribute('data-class'));
      var bit = box.getAttribute('data-bit');
      var flag = bit === 'r' ? BITS[index][0] : bit === 'w' ? BITS[index][1] : BITS[index][2];
      box.checked = Boolean(mode & flag);
    });
    document.getElementById('setuid').checked = Boolean(mode & SPECIAL.setuid);
    document.getElementById('setgid').checked = Boolean(mode & SPECIAL.setgid);
    document.getElementById('sticky').checked = Boolean(mode & SPECIAL.sticky);

    Array.prototype.forEach.call(typeButtons, function (button) {
      button.classList.toggle('is-on', (button.getAttribute('data-type') === 'dir') === isDir);
    });
  }

  function fromInput() {
    try {
      var parsed = parseInput(modeInput.value);
      state.mode = parsed.mode;
      if (parsed.isDir) state.isDir = true;
      modeInput.classList.remove('invalid');
      statusEl.className = 'status';
      statusEl.textContent = parsed.isDir ? 'Read as a folder permission.' : 'Read as a file permission.';
      render();
    } catch (error) {
      modeInput.classList.add('invalid');
      statusEl.className = 'status error';
      statusEl.textContent = error.message;
    }
  }

  function setMode(mode) {
    state.mode = mode;
    modeInput.value = (mode & 0o7777).toString(8);
    statusEl.className = 'status';
    statusEl.textContent = '';
    modeInput.classList.remove('invalid');
    render();
  }

  modeInput.addEventListener('input', fromInput);

  matrix.addEventListener('change', function (event) {
    var box = event.target;
    if (box.id && SPECIAL[box.id] !== undefined) {
      state.mode = box.checked ? (state.mode | SPECIAL[box.id]) : (state.mode & ~SPECIAL[box.id]);
    } else if (box.getAttribute('data-bit')) {
      var index = Number(box.getAttribute('data-class'));
      var bit = box.getAttribute('data-bit');
      var flag = bit === 'r' ? BITS[index][0] : bit === 'w' ? BITS[index][1] : BITS[index][2];
      state.mode = box.checked ? (state.mode | flag) : (state.mode & ~flag);
    }
    modeInput.value = (state.mode & 0o7777).toString(8);
    statusEl.className = 'status';
    statusEl.textContent = '';
    render();
  });

  presets.addEventListener('click', function (event) {
    var chip = event.target.closest('.chip');
    if (!chip) return;
    setMode(parseInt(chip.getAttribute('data-mode'), 8));
  });

  Array.prototype.forEach.call(typeButtons, function (button) {
    button.addEventListener('click', function () {
      state.isDir = button.getAttribute('data-type') === 'dir';
      render();
    });
  });

  render();
})();
