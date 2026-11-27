import sys, sqlite3, pathlib, datetime, os
from PySide6.QtWidgets import *
from PySide6.QtCore import QTimer, QSettings
from PySide6.QtGui import QIcon, QPixmap, QColor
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
class Main(QMainWindow):
 def __init__(self):
  super().__init__(); self.setWindowTitle('Pera Studio Manager'); self.resize(1000,650); self.setStyleSheet('QPushButton {padding:8px 14px;} QTableWidget {gridline-color:#888;}'); w=QWidget(); self.setCentralWidget(w); l=QVBoxLayout(w); self.summary=QLabel(); l.addWidget(self.summary); bar=QHBoxLayout(); l.addLayout(bar)
  for label,fn in [('Müşteri ekle',self.client),('İş / borç ekle',self.job),('Ödeme kaydet',self.pay),('İş durumu',self.status),('Yedek konumu',self.folder),('Şimdi yedekle',self.save),('Yedekten dön',self.restore)]:
   b=QPushButton(label); b.clicked.connect(fn); bar.addWidget(b)
  self.table=QTableWidget(); self.table.setColumnCount(8); self.table.setHorizontalHeaderLabels(['No','Müşteri','İş','Toplam','Ödenen','Kalan','Vade','Durum']); self.table.setSelectionBehavior(QAbstractItemView.SelectRows); self.table.setEditTriggers(QAbstractItemView.NoEditTriggers); self.table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch); l.addWidget(self.table); self.info=QLabel(); l.addWidget(self.info)
  pix=QPixmap(32,32); pix.fill(QColor('#355c91')); self.tray=QSystemTrayIcon(QIcon(pix),self); menu=QMenu(); menu.addAction('Göster',self.show); menu.addAction('Çıkış',QApplication.instance().quit); self.tray.setContextMenu(menu); self.tray.show(); self.refresh(); self.timer=QTimer(self); self.timer.timeout.connect(self.check); self.timer.start(60000); self.bt=QTimer(self); self.bt.timeout.connect(self.periodic); self.bt.start(900000); QTimer.singleShot(1000,self.check)
 def refresh(self):
  rows=db.execute('SELECT j.id,c.name,j.title,j.amount,COALESCE(SUM(p.amount),0),j.due,j.status FROM jobs j JOIN clients c ON c.id=j.client LEFT JOIN payments p ON p.job=j.id GROUP BY j.id ORDER BY j.due').fetchall(); self.table.setRowCount(len(rows)); total=late=0
  for i,(id,n,t,a,p,d,st) in enumerate(rows):
   r=a-p; total+=r; late+=r if d<today() else 0
   for k,v in enumerate([id,n,t,money(a),money(p),money(r),d,st]): self.table.setItem(i,k,QTableWidgetItem(str(v)))
  self.summary.setText(f'  Toplam alacak: {money(total)}     |     Gecikmiş: {money(late)}'); self.info.setText('Yedek: '+str(s.value('backup','Seçilmedi'))+'  |  Son yedek: '+str(s.value('last_backup','Yok')))
 def changed(self):
  db.commit(); self.periodic(); self.refresh()
 def periodic(self):
  if s.value('backup','') and not backup(): self.tray.showMessage('Yedekleme başarısız','Yedek konumunu kontrol edin.')
  self.refresh()
 def client(self):
  n,ok=QInputDialog.getText(self,'Müşteri','Ad soyad');
  if not ok or not n.strip(): return
  p,ok=QInputDialog.getText(self,'Müşteri','Telefon');
  if ok: db.execute('INSERT INTO clients(name,phone) VALUES(?,?)',(n.strip(),p)); self.changed()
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
 def selected(self):
  r=self.table.currentRow(); return int(self.table.item(r,0).text()) if r>=0 else None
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
