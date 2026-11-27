import sys, sqlite3, pathlib, datetime, os
from PySide6.QtWidgets import *
from PySide6.QtCore import QTimer, QSettings, Qt, QDate, QUrl
from PySide6.QtGui import QIcon, QPixmap, QColor, QPainter, QPen, QDesktopServices
ROOT=pathlib.Path.home()/'Library/Application Support/Pera Studio Manager'; ROOT.mkdir(parents=True,exist_ok=True)
DB=ROOT/'pera.sqlite'; db=sqlite3.connect(DB); db.execute('PRAGMA foreign_keys=ON'); db.executescript('CREATE TABLE IF NOT EXISTS clients(id INTEGER PRIMARY KEY,name TEXT NOT NULL,phone TEXT); CREATE TABLE IF NOT EXISTS jobs(id INTEGER PRIMARY KEY,client INTEGER REFERENCES clients(id),title TEXT,amount INTEGER,due TEXT,status TEXT); CREATE TABLE IF NOT EXISTS payments(id INTEGER PRIMARY KEY,job INTEGER REFERENCES jobs(id),amount INTEGER,day TEXT);'); db.commit()
s=QSettings('Pera','Studio Manager')
def today(): return datetime.date.today().isoformat()
def money(n): return f'{n/100:,.2f} TL'
def backup():
 p=s.value('backup','');
 if not p: return False
 try:
  dest=pathlib.Path(p); dest.mkdir(parents=True,exist_ok=True); name=datetime.datetime.now().strftime('pera-%Y%m%d-%H%M%S-%f.sqlite'); tmp=dest/(name+'.tmp'); out=sqlite3.connect(tmp); db.backup(out); ok=out.execute('PRAGMA integrity_check').fetchone()[0]=='ok'; out.close();
  if not ok: raise ValueError('Bütünlük kontrolü başarısız')
  tmp.rename(dest/name); s.setValue('last_backup',str(datetime.datetime.now())); return True
 except Exception as e: s.setValue('backup_error',str(e)); return False
STYLE="""
QWidget {font-family: 'Helvetica Neue', sans-serif; font-size: 13px; color:#282435;}
QWidget#root, QWidget#content, QScrollArea {background:#f6f4f8;}
QFrame#sidebar {background:#353043;}
QLabel#brand {color:#fff;font-size:19px;font-weight:700;}
QLabel#sideSub {color:#c8c0d5;font-size:12px;}
QPushButton#nav {text-align:left;background:transparent;color:#e8e3ef;border:none;padding:12px;border-radius:9px;font-size:14px;}
QPushButton#nav:checked {background:#716080;color:white;font-weight:600;}
QPushButton#nav:hover {background:#51485f;}
QLabel#heading {font-size:30px;font-weight:700;}
QLabel#section {font-size:17px;font-weight:650;}
QLabel#muted {color:#777183;font-size:12px;}
QLabel#body {font-size:14px;}
QLabel#debt {color:#a73548;font-size:14px;font-weight:600;}
QLabel#tag {color:#695397;background:#f0eafa;border-radius:8px;padding:6px;}
QLabel#metricTitle {font-size:13px;font-weight:600;}
QLabel#metricValue {font-size:23px;font-weight:700;}
QFrame#card {background:white;border:1px solid #e8e4ed;border-radius:16px;}
QFrame#card QLabel {background:transparent;}
QPushButton {background:white;border:1px solid #e0dbe8;border-radius:8px;padding:9px 13px;font-weight:600;}
QPushButton:hover {background:#eee9f7;}
QPushButton[primary=true] {background:#7957b7;color:white;border:none;}
QPushButton[primary=true]:hover {background:#68449f;}
QProgressBar {background:#eeeaf2;border:none;border-radius:7px;text-align:center;min-height:17px;color:#30283c;}
QProgressBar::chunk {background:#91c9a4;border-radius:7px;}
QLineEdit,QComboBox,QDoubleSpinBox {background:white;border:1px solid #ddd6e5;border-radius:6px;padding:7px;}
QDialog {background:#f6f4f8;}
"""
class RevenueChart(QWidget):
 def __init__(self):super().__init__(); self.setMinimumHeight(205); self.setMinimumWidth(260)
 def paintEvent(self,event):
  from PySide6.QtCore import QPointF
  painter=QPainter(self); painter.setRenderHint(QPainter.Antialiasing); w=self.width(); h=self.height(); now=datetime.date.today(); months=[]
  for offset in range(5,-1,-1):
   m=now.year*12+now.month-1-offset; key=f'{m//12:04d}-{m%12+1:02d}'; amount=db.execute('SELECT COALESCE(SUM(amount),0) FROM payments WHERE substr(day,1,7)=?',(key,)).fetchone()[0]; months.append((key[5:],amount))
  peak=max(1,max(a for _,a in months)); points=[]; left=18; bottom=h-32; span=max(1,w-36); height=h-65
  painter.setPen(QPen(QColor('#e7e1ed'),1))
  for k in range(4): y=bottom-height*k/3; painter.drawLine(QPointF(left,y),QPointF(w-18,y))
  for j,(label,a) in enumerate(months):
   x=left+span*j/5; y=bottom-height*a/peak; points.append(QPointF(x,y)); painter.setPen(QColor('#777183')); painter.drawText(int(x-8),h-9,label)
  painter.setPen(QPen(QColor('#7957b7'),3))
  for a,b in zip(points,points[1:]):painter.drawLine(a,b)
  painter.setBrush(QColor('#7957b7'))
  for pt in points:painter.drawEllipse(pt,4,4)
class Main(QMainWindow):
 def __init__(self):
  super().__init__(); self.setWindowTitle('Pera Studio Manager'); self.resize(1280,820); self.setMinimumSize(900,650); self.current='Ana Panel'; self.active=None; self.search=''; self.nav={}
  self.setStyleSheet(STYLE); root=QWidget(); root.setObjectName('root'); self.setCentralWidget(root); outer=QHBoxLayout(root); outer.setContentsMargins(0,0,0,0); outer.setSpacing(0)
  side=QFrame(); side.setObjectName('sidebar'); side.setFixedWidth(215); sl=QVBoxLayout(side); sl.setContentsMargins(18,28,18,20); sl.setSpacing(8); outer.addWidget(side)
  brand=QLabel('PERA  /  STUDIO'); brand.setObjectName('brand'); sl.addWidget(brand); sub=QLabel('Yönetim merkezi'); sub.setObjectName('sideSub'); sl.addWidget(sub); sl.addSpacing(26)
  for name,icon in [('Ana Panel','⌂'),('Müşteriler','◎'),('İş Takibi','▣'),('Ödemeler','₺'),('Takvim','▦'),('Teslimatlar','✓'),('Raporlar','↗'),('Yedekleme','◇'),('Ayarlar','⚙')]:
   btn=QPushButton(icon+'   '+name); btn.setCheckable(True); btn.setObjectName('nav'); btn.clicked.connect(lambda checked=False,n=name:self.go(n)); self.nav[name]=btn; sl.addWidget(btn)
  sl.addStretch(); foot=QLabel('●  Yerel veritabanı\n     Pera Studio Manager  0.2.1'); foot.setObjectName('sideSub'); sl.addWidget(foot)
  main=QWidget(); ml=QVBoxLayout(main); ml.setContentsMargins(30,26,30,20); ml.setSpacing(16); outer.addWidget(main,1)
  top=QHBoxLayout(); self.heading=QLabel(); self.heading.setObjectName('heading'); top.addWidget(self.heading); top.addStretch(); top.addWidget(self.button('+ Yeni müşteri',self.client)); top.addWidget(self.button('+ Yeni iş',self.job,True)); ml.addLayout(top)
  self.scroll=QScrollArea(); self.scroll.setWidgetResizable(True); self.scroll.setFrameShape(QFrame.NoFrame); ml.addWidget(self.scroll,1)
  self.info=QLabel(); self.info.setObjectName('muted'); self.info.setWordWrap(True); ml.addWidget(self.info)
  pix=QPixmap(32,32); pix.fill(QColor('#7957b7')); self.tray=QSystemTrayIcon(QIcon(pix),self); menu=QMenu(); menu.addAction('Göster',self.show); menu.addAction('Çıkış',QApplication.instance().quit); self.tray.setContextMenu(menu); self.tray.show(); self.tray.activated.connect(lambda reason:self.show()); self.refresh(); self.timer=QTimer(self); self.timer.timeout.connect(self.check); self.timer.start(60000); self.bt=QTimer(self); self.bt.timeout.connect(self.periodic); self.bt.start(900000); QTimer.singleShot(1000,self.check)
 def button(self,text,fn,primary=False):
  b=QPushButton(text); b.setCursor(Qt.PointingHandCursor); b.setProperty('primary',primary); b.clicked.connect(lambda checked=False:fn()); return b
 def label(self,text,kind='muted'):
  l=QLabel(str(text)); l.setObjectName(kind); l.setWordWrap(True); l.setTextFormat(Qt.PlainText); return l
 def card(self,layout,title=None):
  f=QFrame(); f.setObjectName('card'); v=QVBoxLayout(f); v.setContentsMargins(18,16,18,16); v.setSpacing(10); layout.addWidget(f)
  if title:v.addWidget(self.label(title,'section'))
  return v
 def go(self,name):
  self.current=name; self.active=None; self.refresh()
 def rows(self):
  return db.execute('SELECT j.id,c.name,j.title,j.amount,COALESCE(SUM(p.amount),0),j.due,j.status,c.phone FROM jobs j JOIN clients c ON c.id=j.client LEFT JOIN payments p ON p.job=j.id GROUP BY j.id ORDER BY j.due').fetchall()
 def metric(self,layout,title,value,sub,color):
  f=QFrame(); f.setStyleSheet('QFrame {background:'+color+';border-radius:16px;} QLabel {background:transparent;}'); v=QVBoxLayout(f); v.setContentsMargins(16,16,16,16); v.addWidget(self.label(title,'metricTitle')); v.addWidget(self.label(value,'metricValue')); v.addWidget(self.label(sub)); layout.addWidget(f,1)
 def jobcard(self,layout,row):
  i,n,t,a,p,d,st,phone=row; v=self.card(layout); h=QHBoxLayout(); h.addWidget(self.label(n,'section'),1); h.addWidget(self.label(st,'tag')); v.addLayout(h); v.addWidget(self.label(t+'  •  Vade '+d)); h=QHBoxLayout(); h.addWidget(self.label('Toplam  '+money(a),'body')); h.addWidget(self.label('Kalan  '+money(a-p),'debt')); v.addLayout(h); progress=QProgressBar(); progress.setRange(0,100); progress.setValue(round(100*p/a) if a else 0); progress.setFormat('%p% ödendi'); v.addWidget(progress); h=QHBoxLayout(); h.addWidget(self.button('Detay',lambda:self.detail(i))); h.addWidget(self.button('Ödeme al',lambda:self.action(i,self.pay),True)); h.addWidget(self.button('Durum',lambda:self.action(i,self.status))); v.addLayout(h)
 def action(self,i,fn):
  self.active=i; fn()
 def detail(self,i):
  self.active=i; self.current='Müşteri Profili'; self.refresh()
 def refresh(self):
  rows=self.rows(); self.heading.setText(self.current); [b.setChecked(n==self.current) for n,b in self.nav.items()]; self.info.setText('Yedekleme: '+str(s.value('backup','Seçilmedi'))+'   •   Son başarılı yedek: '+str(s.value('last_backup','Yok'))); content=QWidget(); content.setObjectName('content'); v=QVBoxLayout(content); v.setContentsMargins(0,0,4,0); v.setSpacing(14)
  if self.current=='Ana Panel':
   v.addWidget(self.label('Stüdyonuzun finans ve iş durumuna genel bakış.')); h=QHBoxLayout(); h.setSpacing(12); v.addLayout(h); total=sum(max(0,r[3]-r[4]) for r in rows); late=sum(max(0,r[3]-r[4]) for r in rows if r[5]<today()); daily=db.execute('SELECT COALESCE(SUM(amount),0) FROM payments WHERE day=?',(today(),)).fetchone()[0]; active=sum(r[6]!='Teslim edildi' for r in rows)
   self.metric(h,'Toplam alacak',money(total),'Bekleyen tahsilatlar','#e5f2e9'); self.metric(h,'Bugünkü tahsilat',money(daily),'Kasa hareketleri','#e8eefb'); self.metric(h,'Geciken ödemeler',money(late),'Vadesi geçmiş','#fbe8e9'); self.metric(h,'Aktif işler',str(active),'Teslim edilmemiş','#eee8fa')
   h=QHBoxLayout(); v.addLayout(h); c=self.card(h,'Tahsilat grafiği'); c.addWidget(RevenueChart()); rem=self.card(h,'Yaklaşan hatırlatmalar'); upcoming=[r for r in rows if r[3]>r[4] and r[5]<=(datetime.date.today()+datetime.timedelta(days=7)).isoformat()];
   for r in upcoming[:5]: rem.addWidget(self.label(r[1]+'  •  '+money(r[3]-r[4]),'body')); rem.addWidget(self.label(('Gecikti' if r[5]<today() else 'Vade')+'  '+r[5]))
   if not upcoming:rem.addWidget(self.label('Yaklaşan ödeme yok.'))
   rem.addStretch(); v.addWidget(self.label('Aktif işlerden öne çıkanlar','section'))
   for r in [r for r in rows if r[6]!='Teslim edildi'][:5]:self.jobcard(v,r)
  elif self.current=='Müşteriler':
   v.addWidget(self.label('Müşteri kartları ve bağlı işler.'))
   clients=db.execute('SELECT id,name,phone FROM clients ORDER BY id DESC').fetchall(); v.addWidget(self.button('+ Müşteri ekle',self.client,True))
   if not clients:v.addWidget(self.label('Henüz müşteri yok. Yukarıdaki butonla ilk müşterinizi ekleyin.'))
   for i,n,p in clients:
    c=self.card(v,n); c.addWidget(self.label(p or 'Telefon eklenmemiş')); matches=[r for r in rows if db.execute('SELECT client FROM jobs WHERE id=?',(r[0],)).fetchone()[0]==i]; c.addWidget(self.label(str(len(matches))+' iş  •  Kalan '+money(sum(r[3]-r[4] for r in matches))))
    for r in matches:c.addWidget(self.button(r[2]+'  →',lambda i=r[0]:self.detail(i)))
  elif self.current=='Müşteri Profili':
   r=next((r for r in rows if r[0]==self.active),None)
   if r:
    i,n,t,a,p,d,st,phone=r; v.addWidget(self.button('← Müşteriler',lambda:self.go('Müşteriler'))); self.jobcard(v,r); c=self.card(v,'İletişim ve hatırlatma'); c.addWidget(self.label(phone or 'Telefon eklenmemiş')); c.addWidget(self.button('WhatsApp ile hatırlat',lambda:self.whatsapp(r),True)); c=self.card(v,'Ödeme geçmişi')
    for amount,day in db.execute('SELECT amount,day FROM payments WHERE job=? ORDER BY day DESC',(i,)):c.addWidget(self.label(day+'  •  '+money(amount),'body'))
  elif self.current in ('İş Takibi','Ödemeler','Teslimatlar'):
   v.addWidget(self.label('İş kartları üzerinden ödeme ve teslimat durumlarını yönetin.')); subset=[r for r in rows if self.current!='Ödemeler' or r[3]>r[4]]
   if self.current=='Teslimatlar':subset=sorted(subset,key=lambda r:r[6]=='Teslim edildi')
   if not subset:v.addWidget(self.label('Henüz kayıt bulunmuyor.'))
   for r in subset:self.jobcard(v,r)
  elif self.current=='Takvim':
   c=self.card(v,'Ödeme vadeleri'); cal=QCalendarWidget(); c.addWidget(cal); agenda=QVBoxLayout(); c.addLayout(agenda)
   def day(q):
    while agenda.count():
     item=agenda.takeAt(0); item.widget().deleteLater() if item.widget() else None
    subset=[r for r in rows if r[5]==q.toString('yyyy-MM-dd')]; agenda.addWidget(self.label(q.toString('dd.MM.yyyy'),'section'))
    for r in subset:agenda.addWidget(self.button(r[1]+'  •  '+money(r[3]-r[4]),lambda i=r[0]:self.detail(i)))
    if not subset:agenda.addWidget(self.label('Bu tarihte vade yok.'))
   cal.clicked.connect(day); day(cal.selectedDate())
  elif self.current=='Raporlar':
   c=self.card(v,'Son 6 ay tahsilatları'); c.addWidget(RevenueChart()); c.addWidget(self.label('Toplam tahsilat: '+money(sum(r[4] for r in rows)),'section'))
  else:
   c=self.card(v,'Veritabanı ve yedekleme'); c.addWidget(self.label('Aktif veritabanı: '+str(DB))); c.addWidget(self.label('Yedek klasörü: '+str(s.value('backup','Seçilmedi')))); c.addWidget(self.label('Her 15 dakikada ve kayıt değişikliğinde otomatik yedekleme.')); c.addWidget(self.button('Yedek klasörü seç',self.folder,True)); c.addWidget(self.button('Şimdi yedekle',self.save)); c.addWidget(self.button('Yedekten geri yükle',self.restore)); c.addWidget(self.button('Bildirimleri kontrol et',self.check))
  v.addStretch(); self.scroll.setWidget(content)
 def whatsapp(self,r):
  import re,urllib.parse
  phone=re.sub(r'[^0-9]','',r[7] or '')
  if len(phone)==11 and phone.startswith('0'):phone='90'+phone[1:]
  elif len(phone)==10:phone='90'+phone
  if not phone: QMessageBox.information(self,'WhatsApp','Telefon numarası bulunamadı.'); return
  text=f'Merhaba {r[1]}, {r[2]} için kalan {money(r[3]-r[4])} tutarındaki ödemenizin vadesi {r[5]}. Teşekkürler, Pera Ajans.'
  QDesktopServices.openUrl(QUrl('https://wa.me/'+phone+'?text='+urllib.parse.quote(text)))
 def changed(self):
  db.commit(); self.periodic(); self.refresh()
 def periodic(self):
  if s.value('backup','') and not backup(): self.tray.showMessage('Yedekleme başarısız','Yedek konumunu kontrol edin.')
  self.refresh()
 def client(self):
  dialog=QDialog(self); dialog.setWindowTitle('Yeni müşteri'); dialog.setMinimumWidth(420)
  layout=QVBoxLayout(dialog); layout.setContentsMargins(24,24,24,24); layout.setSpacing(14)
  layout.addWidget(self.label('Yeni müşteri','heading')); layout.addWidget(self.label('Müşteri bilgilerini girin. Telefon isteğe bağlıdır.'))
  form=QFormLayout(); name=QLineEdit(); name.setPlaceholderText('Ad soyad / çift isimleri'); phone=QLineEdit(); phone.setPlaceholderText('05xx xxx xx xx'); form.addRow('Ad soyad *',name); form.addRow('Telefon',phone); layout.addLayout(form)
  error=self.label('','debt'); layout.addWidget(error)
  buttons=QHBoxLayout(); buttons.addStretch(); cancel=self.button('Vazgeç',dialog.reject); save=self.button('Müşteriyi kaydet',lambda:submit(),True); save.setDefault(True); buttons.addWidget(cancel); buttons.addWidget(save); layout.addLayout(buttons)
  def submit():
   if dialog.result()==QDialog.DialogCode.Accepted: return
   n=name.text().strip(); p=phone.text().strip()
   if not n:
    error.setText('Lütfen müşteri adını girin.'); name.setFocus(); return
   try:
    with db: db.execute('INSERT INTO clients(name,phone) VALUES(?,?)',(n,p))
   except sqlite3.Error as exc:
    error.setText('Kayıt yapılamadı: '+str(exc)); return
   dialog.accept()
  name.returnPressed.connect(submit); phone.returnPressed.connect(submit); name.setFocus()
  if dialog.exec()!=QDialog.DialogCode.Accepted: return
  self.go('Müşteriler')
  if s.value('backup','') and not backup(): self.tray.showMessage('Yedekleme başarısız','Müşteri kaydedildi; yedek konumunu kontrol edin.')
  self.refresh(); QMessageBox.information(self,'Müşteri kaydedildi','Müşteri başarıyla eklendi. Yeni iş butonuyla iş ve borç kaydı oluşturabilirsiniz.')
 def job(self):
  cs=db.execute('SELECT id,name FROM clients').fetchall();
  if not cs: QMessageBox.information(self,'Müşteri','Önce müşteri ekleyin.'); return
  options=[f'{i} — {n}' for i,n in cs]; c,ok=QInputDialog.getItem(self,'İş','Müşteri',options,editable=False)
  if not ok:return
  t,ok=QInputDialog.getText(self,'İş','İş açıklaması');
  if not ok or not t.strip():return
  a,ok=QInputDialog.getDouble(self,'Borç','Tutar (TL)',0,0.01,100000000,2);
  if not ok:return
  d,ok=QInputDialog.getText(self,'Vade','YYYY-MM-DD',text=today());
  if not ok:return
  try: d=datetime.date.fromisoformat(d).isoformat()
  except ValueError: QMessageBox.warning(self,'Hata','Geçersiz tarih'); return
  db.execute('INSERT INTO jobs(client,title,amount,due,status) VALUES(?,?,?,?,?)',(int(c.split(' — ')[0]),t,round(a*100),d,'Bekliyor')); self.changed()
 def selected(self): return self.active
 def pay(self):
  i=self.selected();
  if i is None:return
  r=db.execute('SELECT amount-COALESCE((SELECT SUM(amount) FROM payments WHERE job=jobs.id),0) FROM jobs WHERE id=?',(i,)).fetchone()[0]
  if r<=0:return
  a,ok=QInputDialog.getDouble(self,'Ödeme','Tahsilat (TL)',r/100,.01,r/100,2)
  if ok: db.execute('INSERT INTO payments(job,amount,day) VALUES(?,?,?)',(i,round(a*100),today())); self.changed()
 def status(self):
  i=self.selected();
  if i is None:return
  v,ok=QInputDialog.getItem(self,'Durum','İş durumu',['Bekliyor','Çekim tamamlandı','Düzenleme','Teslim edildi'],editable=False)
  if ok: db.execute('UPDATE jobs SET status=? WHERE id=?',(v,i)); self.changed()
 def folder(self):
  p=QFileDialog.getExistingDirectory(self,'Yedek klasörü');
  if p: s.setValue('backup',p); self.save()
 def save(self):
  QMessageBox.information(self,'Yedekleme','Yedek alındı.' if backup() else 'Yedek alınamadı. Konumu kontrol edin.'); self.refresh()
 def restore(self):
  p,_=QFileDialog.getOpenFileName(self,'Yedek seç','','SQLite (*.sqlite)');
  if not p:return
  if QMessageBox.question(self,'Geri yükleme','Mevcut kayıtlar değişecek. Devam edilsin mi?')!=QMessageBox.Yes:return
  try:
   src=sqlite3.connect(pathlib.Path(p).resolve().as_uri()+'?mode=ro',uri=True)
   if src.execute('PRAGMA integrity_check').fetchone()[0]!='ok' or not {'clients','jobs','payments'}.issubset({r[0] for r in src.execute("SELECT name FROM sqlite_master WHERE type='table'")}): raise ValueError('Geçersiz yedek')
   safety=sqlite3.connect(ROOT/('before-restore-'+datetime.datetime.now().strftime('%Y%m%d-%H%M%S-%f')+'.sqlite')); db.backup(safety); safety.close(); src.backup(db); src.close(); self.refresh()
  except Exception as e: QMessageBox.warning(self,'Hata',str(e))
 def check(self):
  rows=db.execute('SELECT c.name,j.title,j.due,j.amount-COALESCE((SELECT SUM(amount) FROM payments WHERE job=j.id),0) FROM jobs j JOIN clients c ON c.id=j.client').fetchall(); due=[f'{n}: {money(a)} ({d})' for n,t,d,a in rows if a>0 and (datetime.date.fromisoformat(d)-datetime.date.today()).days in [7,3,1,0] or a>0 and d<today()];
  if due and s.value('last_notice','')!=today(): self.tray.showMessage('Bekleyen tahsilatlar','\n'.join(due[:5])); s.setValue('last_notice',today())
 def closeEvent(self,e): self.hide(); e.ignore()
app=QApplication(sys.argv); app.setQuitOnLastWindowClosed(False); m=Main(); m.show(); app.aboutToQuit.connect(backup); sys.exit(app.exec())
