document.querySelector('#menu')?.addEventListener('click',()=>document.querySelector('#nav').classList.toggle('open'));
document.querySelector('#search')?.addEventListener('input',e=>{for(const el of document.querySelectorAll('[data-search]'))el.hidden=!el.dataset.search.toLowerCase().includes(e.target.value.toLowerCase())});
