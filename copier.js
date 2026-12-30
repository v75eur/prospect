(()=>{
  const morceaux=t=>{const l=[];let b='';for(const m of t.match(/\S{1,100}\s*/g)||[]){if(new TextEncoder().encode(b+m).length>450){l.push(b);b=''}b+=m}if(b)l.push(b);return l};
  async function traduire(t,langue){
    let r='';
    for(const m of morceaux(t)){
      const d=await(await fetch('https://api.mymemory.translated.net/get?langpair=Autodetect|'+langue+'&q='+encodeURIComponent(m))).json();
      if(/DISTINCT/i.test(d.responseDetails||''))r+=m;
      else if(Number(d.responseStatus)!==200)throw new Error(d.responseDetails);
      else r+=d.responseData.translatedText+(/\n\s*$/.test(m)?'\n':' ');
    }
    return r.trim();
  }
  function contenu(art){
    const textes=[],liens=[];
    for(const x of art.children){
      if(x.matches('button,select,.neuf,.copie'))continue;
      const ancres=x.matches('a')?[x]:[...x.querySelectorAll('a')];
      for(const a of ancres)if(!a.href.includes('translate.google.com'))liens.push(a.href);
      if(x.matches('a'))continue;
      const morceau=x.matches('details')?[...x.children].filter(c=>!c.matches('summary,button')).map(c=>c.textContent).join('\n'):x.textContent;
      if(morceau.trim())textes.push(morceau.trim());
    }
    return{texte:textes.join('\n'),liens:[...new Set(liens)].join('\n')};
  }
  async function ecrire(t){
    try{await navigator.clipboard.writeText(t);return true}catch(e){}
    const z=document.createElement('textarea');z.value=t;document.body.append(z);z.select();
    const ok=document.execCommand('copy');z.remove();return ok;
  }
  function bouton(art,langue,nom){
    const b=document.createElement('button');
    b.type='button';b.textContent=nom;b.style.cssText='display:block;width:100%;font:inherit;padding:8px;margin:6px 0';
    let pret=null;
    b.onclick=async()=>{
      try{
        if(!pret){
          b.disabled=true;b.textContent='Préparation…';
          const{texte,liens}=contenu(art);
          pret=await traduire(texte.slice(0,2000),langue)+(texte.length>2000?'\n[Texte coupé]':'')+'\n'+liens;
        }
        const ok=await ecrire(pret);
        b.textContent=ok?'Copié ✓':'Touche encore pour copier';
        if(ok)pret=null;
        setTimeout(()=>{if(ok)b.textContent=nom},2000);
      }catch(e){b.textContent='Traduction indisponible, réessayer'}
      b.disabled=false;
    };
    return b;
  }
  function preparer(){
    for(const art of document.querySelectorAll('article:not([data-copie])')){
      art.dataset.copie='1';
      const boite=document.createElement('div');boite.className='copie';boite.translate=false;
      boite.append(bouton(art,'fr','Copier en français'),bouton(art,'en','Copier en anglais'));
      art.append(boite);
    }
  }
  new MutationObserver(preparer).observe(document.body,{childList:true,subtree:true});
  preparer();
})();
