(() => {
const { Button, IconButton, Input, Select, Field, Card, DataTable, FilterBar, StatCard, DescriptionList, TransactionSummary, Thumb, Money, DateText, Tag, Badge, StatusBadge, PageHeader, Tabs, Pagination, Alert, StateView, SegmentedControl, SidePanel, Icon, Switch, AISuggestion } = window.SmallBizManagerDesignSystem_43da45;
const D = window.SB_DATA;
const stockTone = (q) => (q <= 0 ? 'var(--red-700)' : q <= 10 ? 'var(--amber-700)' : 'var(--green-700)');

function LoginScreen({ onLogin }) {
  const [u, setU] = React.useState('ketoan.ha');
  const [p, setP] = React.useState('');
  const [err, setErr] = React.useState('');
  const [busy, setBusy] = React.useState(false);
  const submit = (e) => { e.preventDefault(); if (!p) { setErr('Vui lòng nhập mật khẩu'); return; } setBusy(true); setTimeout(() => onLogin(), 700); };
  return (
    <div style={{ minHeight: '100%', height: '100%', display: 'grid', placeItems: 'center', position: 'relative', backgroundImage: 'url(../../assets/images/login-bg.jpg)', backgroundSize: 'cover', backgroundPosition: 'center' }}>
      <div style={{ position: 'absolute', inset: 0, background: 'rgba(15,23,42,.55)' }} />
      <form onSubmit={submit} style={{ position: 'relative', width: 380, background: 'var(--surface-card)', borderRadius: 16, boxShadow: 'var(--shadow-lg)', padding: '32px 32px 24px', display: 'flex', flexDirection: 'column', gap: 18 }}>
        <div style={{ display: 'flex', flexDirection: 'column', alignItems: 'center', gap: 10, marginBottom: 4 }}>
          {document.documentElement.dataset.theme === 'dark' ? <div style={{ display: 'flex', alignItems: 'center', gap: 12 }}><img src="../../assets/smallbiz-mark.png" alt="" style={{ height: 48 }} /><span style={{ font: '700 22px/1.05 var(--font-sans)', color: 'var(--text-strong)', letterSpacing: '-0.02em' }}>SmallBiz<br />Manager</span></div> : <img src="../../assets/smallbiz-lockup.png" alt="SmallBiz Manager" style={{ height: 56 }} />}
          <p style={{ fontSize: 13, color: 'var(--text-muted)' }}>Hệ thống hỗ trợ quản lý doanh nghiệp</p>
        </div>
        <Field label="Tên đăng nhập"><Input size="lg" icon="user" value={u} onChange={(e) => setU(e.target.value)} /></Field>
        <Field label="Mật khẩu" error={err}><Input size="lg" icon="lock" type="password" placeholder="••••••" value={p} error={!!err} onChange={(e) => { setP(e.target.value); setErr(''); }} autoFocus /></Field>
        <Button variant="primary" size="lg" block type="submit" loading={busy}>Đăng nhập</Button>
        <p style={{ fontSize: 11, color: 'var(--text-muted)', textAlign: 'center' }}>© 2026 SmallBiz · Nhập mật khẩu bất kỳ để xem bản mô phỏng</p>
      </form>
    </div>
  );
}

function HomeScreen({ go, user, openAI }) {
  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 20 }}>
      <PageHeader title={'Chào ' + user.name.split(' ').slice(-1)[0] + ','} description="Thứ Tư, 28/10/2026 · Siêu thị Minh Anh" actions={<><Button icon="export">Xuất báo cáo</Button><Button variant="primary" icon="shopping-cart" onClick={() => go('invoices')}>Bán hàng (POS)</Button></>} />
      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(4, minmax(0,1fr))', gap: 12 }}>
        <StatCard label="Doanh thu hôm nay" value="18.450.000" unit="đ" delta={12.4} deltaLabel="so với hôm qua" />
        <StatCard label="Hóa đơn hôm nay" value="126" delta={-3.1} deltaLabel="so với hôm qua" />
        <StatCard label="Tiền chờ đối soát" value="5.230.000" unit="đ" icon="bank" deltaLabel="3 giao dịch" onClick={() => go('bank')} />
        <StatCard label="Sắp hết hàng" value="9" icon="warning" deltaLabel="mặt hàng ≤ 10 đơn vị" onClick={() => go('products')} />
      </div>
      <div style={{ display: 'grid', gridTemplateColumns: 'minmax(0,1fr) 360px', gap: 16, alignItems: 'start' }}>
        <Card flush title="Hóa đơn gần đây" actions={<Button size="sm" variant="ghost" iconRight="right" onClick={() => go('invoices')}>Xem tất cả</Button>}>
          <DataTable compact rows={D.invoices} columns={[
            { key: 'id', title: 'Số hóa đơn', render: (r) => <span className="sb-mono sb-table__primary">{r.id}</span> },
            { key: 'time', title: 'Thời gian', render: (r) => <DateText value={r.time} mode="datetime" /> },
            { key: 'customer', title: 'Khách hàng' },
            { key: 'method', title: 'Thanh toán', render: (r) => <StatusBadge kind="payment" status={r.method} size="sm" /> },
            { key: 'total', title: 'Tổng tiền', align: 'num', render: (r) => <Money value={r.total} strong /> },
            { key: 'status', title: 'Trạng thái', render: (r) => <StatusBadge kind="invoice" status={r.status} /> }]} />
        </Card>
        <div style={{ display: 'flex', flexDirection: 'column', gap: 12 }}>
          <Card title="Cần xử lý" icon="bell">
            <div style={{ display: 'flex', flexDirection: 'column', gap: 10 }}>
              <Alert tone="warning" title="3 giao dịch chờ đối soát" actions={<Button size="sm" onClick={() => go('bank')}>Đối soát</Button>}>Tiền đã về nhưng chưa gắn hóa đơn.</Alert>
              <Alert tone="info" title="2 phiếu kiểm kê chờ duyệt">KK-0031, KK-0032 · Kho chính</Alert>
              <Alert tone="danger" title="Gạo ST25 túi 5kg đã hết hàng" />
            </div>
          </Card>
          <AISuggestion label="Trợ lý gợi ý" unsavedLabel={null} actions={<Button size="sm" variant="ai" icon="robot" onClick={openAI}>Hỏi trợ lý</Button>}>
            Kỳ kê khai thuế GTGT quý 4/2026 kết thúc ngày 31/12. Trợ lý có thể ước tính số thuế phải nộp từ hóa đơn đã ghi nhận.
          </AISuggestion>
        </div>
      </div>
    </div>
  );
}

function ProductsScreen({ go, canWrite }) {
  const [tab, setTab] = React.useState('p');
  const [q, setQ] = React.useState('');
  const [cat, setCat] = React.useState('');
  const [page, setPage] = React.useState(1);
  const cats = [...new Set(D.products.map((p) => p.cat))];
  const rows = D.products.filter((p) => (!q || (p.name + p.sku + p.barcode).toLowerCase().includes(q.toLowerCase())) && (!cat || p.cat === cat));
  const chips = [q && { key: 'q', label: 'Từ khóa: ' + q, onRemove: () => setQ('') }, cat && { key: 'c', label: 'Nhóm: ' + cat, onRemove: () => setCat('') }].filter(Boolean);
  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 18 }}>
      <PageHeader title="Sản phẩm & biến thể" description="Quản lý sản phẩm, biến thể, nhóm hàng, tồn kho, hình ảnh và tra cứu nhanh theo mã vạch."
        actions={<><IconButton icon="reload" label="Tải lại dữ liệu" variant="secondary" /><Button icon="scan">Tra cứu POS</Button>{canWrite && <Button variant="primary" icon="plus">Thêm sản phẩm</Button>}</>} />
      <Tabs value={tab} onChange={setTab} tabs={[{ value: 'p', label: 'Sản phẩm', count: 248 }, { value: 'c', label: 'Nhóm hàng', count: 14 }]} />
      {tab === 'c' ? <Card><StateView kind="empty" title="Nhóm hàng" description="Màn hình nhóm hàng không nằm trong bộ UI kit này." /></Card> : (
        <Card flush>
          <FilterBar resultLabel={rows.length + ' sản phẩm'} onReset={() => { setQ(''); setCat(''); }} chips={chips}>
            <Field label="Tìm sản phẩm" style={{ flex: '1 1 280px', maxWidth: 360 }}><Input icon="search" placeholder="Tên, SKU hoặc mã vạch…" value={q} onChange={(e) => setQ(e.target.value)} /></Field>
            <Field label="Nhóm sản phẩm" style={{ width: 200 }}><Select placeholder="Tất cả nhóm" options={cats} value={cat} onChange={(e) => setCat(e.target.value)} /></Field>
            <Field label="Tồn kho" style={{ width: 160 }}><Select placeholder="Tất cả" options={['Còn hàng', 'Sắp hết', 'Hết hàng']} /></Field>
          </FilterBar>
          <DataTable rows={rows} onRowClick={(r) => go('product', r.id)}
            empty={<StateView compact kind="no-results" description="Thử bỏ bớt bộ lọc hoặc tìm theo mã vạch." actions={<Button size="sm" icon="undo" onClick={() => { setQ(''); setCat(''); }}>Xóa lọc</Button>} />}
            columns={[
              { key: 'name', title: 'Sản phẩm', render: (r) => <div style={{ display: 'flex', alignItems: 'center', gap: 12 }}><Thumb size={40} /><div style={{ minWidth: 0 }}><div className="sb-table__primary">{r.name}</div><div className="sb-table__secondary"><span className="sb-mono">{r.sku}</span> · {r.unit}</div></div></div> },
              { key: 'cat', title: 'Nhóm', width: 160, render: (r) => <Tag>{r.cat}</Tag> },
              { key: 'vat', title: 'VAT', width: 150, render: (r) => <div><div style={{ fontWeight: 500 }}>{r.vat}%</div><div className="sb-table__secondary">{r.vatName}</div></div> },
              { key: 'variants', title: 'Biến thể', width: 90, align: 'center', render: (r) => <span className="sb-num">{r.variants}</span> },
              { key: 'price', title: 'Giá bán', width: 130, align: 'num', render: (r) => <Money value={r.price} /> },
              { key: 'stock', title: 'Tồn kho', width: 120, align: 'num', render: (r) => <span style={{ fontWeight: 600, color: stockTone(r.stock) }}>{r.stock.toLocaleString('vi-VN')} <span style={{ fontWeight: 400, color: 'var(--text-muted)', fontSize: 12 }}>{r.unit}</span></span> },
              { key: 'a', title: '', width: 50, align: 'right', render: () => <Icon name="right" size={11} style={{ color: 'var(--slate-400)' }} /> }]} />
          <div style={{ padding: '12px 18px', borderTop: '1px solid var(--border-subtle)' }}><Pagination page={page} pageSize={20} total={248} unit="sản phẩm" onChange={setPage} /></div>
        </Card>
      )}
    </div>
  );
}

function ProductDetailScreen({ id, openAI, aiOpen, canWrite, toast }) {
  const p = D.products.find((x) => x.id === id) || D.products[0];
  const variants = D.variants[p.id] || [{ id: 1, name: 'Mặc định', sku: p.sku, barcode: p.barcode, price: p.price, stock: p.stock }];
  const [tab, setTab] = React.useState('info');
  const [active, setActive] = React.useState(true);
  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 18 }}>
      <PageHeader title={p.name} meta={<StatusBadge kind="stock" status={p.stock <= 0 ? 'OUT' : p.stock <= 10 ? 'LOW' : 'IN_STOCK'} />}
        description={<span><span className="sb-mono">{p.sku}</span> · Mã vạch <span className="sb-mono">{p.barcode}</span></span>}
        actions={<>{!aiOpen && <Button variant="ai" icon="robot" onClick={openAI}>Hỏi trợ lý về sản phẩm này</Button>}{canWrite && <Button icon="edit">Sửa</Button>}{canWrite && <IconButton icon="delete" label="Xóa sản phẩm" variant="danger-ghost" />}</>} />
      <Tabs value={tab} onChange={setTab} tabs={[{ value: 'info', label: 'Thông tin' }, { value: 'variants', label: 'Biến thể', count: variants.length }, { value: 'history', label: 'Lịch sử kho' }]} />
      {tab === 'history' ? <Card><StateView kind="empty" icon="history" title="Lịch sử kho" description="Màn hình lịch sử nhập – xuất không nằm trong bộ UI kit này." /></Card> : (
        <div style={{ display: 'grid', gridTemplateColumns: aiOpen ? 'minmax(0,1fr)' : 'minmax(0,1fr) 300px', gap: 16, alignItems: 'start' }}>
          <div style={{ display: 'flex', flexDirection: 'column', gap: 16, minWidth: 0 }}>
            {tab === 'info' && <Card title="Thông tin chung" icon="file-text">
              <div style={{ display: 'flex', gap: 20 }}>
                <Thumb size={96} />
                <div style={{ flex: 1, minWidth: 0, display: 'flex', flexDirection: 'column', gap: 16 }}>
                  <DescriptionList layout="stacked" items={[{ label: 'Nhóm hàng', value: p.cat }, { label: 'Đơn vị tính', value: p.unit }, { label: 'Mức thuế VAT', value: <span style={{ display: 'inline-flex', gap: 6, alignItems: 'center' }}><Tag tone="info">{p.vat}%</Tag>{p.vatName}</span> }, { label: 'Giá vốn bình quân', value: <Money value={p.cost} /> }, { label: 'Giá bán', value: <Money value={p.price} /> }, { label: 'Ngày tạo', value: '12/03/2026' }]} />
                  <div style={{ fontSize: 13, color: 'var(--text-secondary)' }}>{p.desc}</div>
                </div>
              </div>
            </Card>}
            <Card flush title="Biến thể" subtitle={variants.length + ' biến thể · tồn kho theo kho chính'}>
              <DataTable compact rows={variants} columns={[
                { key: 'name', title: 'Tên biến thể', render: (v) => <span className="sb-table__primary">{v.name}</span> },
                { key: 'sku', title: 'SKU', render: (v) => <span className="sb-mono">{v.sku}</span> },
                { key: 'barcode', title: 'Mã vạch', render: (v) => <span className="sb-mono">{v.barcode}</span> },
                { key: 'price', title: 'Giá bán', align: 'num', render: (v) => <Money value={v.price} /> },
                { key: 'stock', title: 'Tồn kho', align: 'num', render: (v) => <span style={{ fontWeight: 600, color: stockTone(v.stock) }}>{v.stock}</span> }]} />
            </Card>
          </div>
          {!aiOpen && <div style={{ display: 'flex', flexDirection: 'column', gap: 16 }}>
            <Card title="Tồn kho">
              <div className="sb-stat__value" style={{ color: stockTone(p.stock) }}>{p.stock.toLocaleString('vi-VN')}<span className="sb-stat__unit">{p.unit}</span></div>
              <div style={{ fontSize: 12, color: 'var(--text-muted)', marginTop: 4 }}>Giá trị tồn: <Money value={p.stock * p.cost} /></div>
            </Card>
            <Card title="Bán hàng"><Switch label="Đang kinh doanh" checked={active} onChange={(e) => { setActive(e.target.checked); toast({ tone: 'success', title: e.target.checked ? 'Đã mở bán sản phẩm' : 'Đã ngừng bán sản phẩm', description: p.name }); }} /></Card>
          </div>}
        </div>
      )}
    </div>
  );
}

function BankScreen({ toast }) {
  const [filter, setFilter] = React.useState('all');
  const [rows, setRows] = React.useState(D.bank);
  const [open, setOpen] = React.useState(null);
  const count = (s) => rows.filter((r) => r.status === s).length;
  const shown = rows.filter((r) => filter === 'all' || r.status === filter);
  const tx = rows.find((r) => r.id === open);
  const resolve = (status, invoice) => { setRows((rs) => rs.map((r) => (r.id === open ? { ...r, status, invoice: invoice || r.invoice } : r))); setOpen(null); toast({ tone: 'success', title: status === 'MATCHED' ? 'Đã gắn giao dịch với hóa đơn' : 'Đã đánh dấu cần hoàn tiền', description: tx.id + ' · ' + Money.format(tx.amount) }); };
  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 18 }}>
      <PageHeader title="Đối soát ngân hàng" description="Tiền về tài khoản Vietcombank được tự động khớp với hóa đơn chuyển khoản. Xử lý tay các giao dịch còn lệch." actions={<><Button icon="sync">Đồng bộ</Button><Button icon="export">Xuất Excel</Button></>} />
      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(3, minmax(0,1fr))', gap: 12 }}>
        <StatCard label="Tiền về hôm nay" value="3.810.000" unit="đ" deltaLabel="3 giao dịch" />
        <StatCard label="Chờ đối soát" value={String(count('UNMATCHED') + count('AMOUNT_MISMATCH'))} icon="clock-circle" deltaLabel="giao dịch cần xử lý" />
        <StatCard label="Cần hoàn tiền" value={String(count('NEEDS_REFUND'))} icon="undo" deltaLabel="giao dịch" />
      </div>
      <Card flush>
        <div style={{ padding: '14px 18px', borderBottom: '1px solid var(--border-subtle)', display: 'flex', gap: 12, alignItems: 'center', flexWrap: 'wrap' }}>
          <SegmentedControl value={filter} onChange={setFilter} ariaLabel="Trạng thái" options={[{ value: 'all', label: 'Tất cả', count: rows.length }, { value: 'UNMATCHED', label: 'Chờ đối soát', count: count('UNMATCHED') }, { value: 'AMOUNT_MISMATCH', label: 'Lệch số tiền', count: count('AMOUNT_MISMATCH') }, { value: 'NEEDS_REFUND', label: 'Cần hoàn tiền', count: count('NEEDS_REFUND') }, { value: 'MATCHED', label: 'Đã khớp', count: count('MATCHED') }]} />
          <div style={{ marginLeft: 'auto', width: 260 }}><Input size="sm" icon="search" placeholder="Nội dung chuyển khoản, số tiền…" /></div>
        </div>
        <DataTable rows={shown} onRowClick={(r) => setOpen(r.id)} empty={<StateView compact kind="empty" icon="check-circle" title="Không còn giao dịch nào ở trạng thái này" />} columns={[
          { key: 'id', title: 'Mã GD', width: 90, render: (r) => <span className="sb-mono">{r.id}</span> },
          { key: 'time', title: 'Thời gian', width: 150, render: (r) => <DateText value={r.time} mode="datetime" /> },
          { key: 'content', title: 'Nội dung chuyển khoản', render: (r) => <div><div className="sb-table__primary sb-mono" style={{ fontSize: 12 }}>{r.content}</div><div className="sb-table__secondary">{r.bank}</div></div> },
          { key: 'invoice', title: 'Hóa đơn', width: 140, render: (r) => r.invoice ? <span className="sb-mono">{r.invoice}</span> : <span style={{ color: 'var(--text-muted)' }}>—</span> },
          { key: 'amount', title: 'Số tiền', width: 140, align: 'num', render: (r) => <Money value={r.amount} signed tone="positive" strong /> },
          { key: 'status', title: 'Trạng thái', width: 150, render: (r) => <StatusBadge kind="bank" status={r.status} /> }]} />
      </Card>
      {tx && <SidePanel overlay eyebrow={'Giao dịch ' + tx.id} title={Money.format(tx.amount, { signed: true }) + ' · ' + tx.bank} onClose={() => setOpen(null)}
        footer={['UNMATCHED', 'AMOUNT_MISMATCH'].includes(tx.status) ? <><Button variant="danger-ghost" onClick={() => resolve('NEEDS_REFUND')}>Cần hoàn tiền</Button><Button variant="primary" icon="link" onClick={() => resolve('MATCHED', tx.invoice || 'HD-2026-00409')}>Gắn hóa đơn</Button></> : <Button onClick={() => setOpen(null)}>Đóng</Button>}>
        <div style={{ display: 'flex', flexDirection: 'column', gap: 18 }}>
          <StatusBadge kind="bank" status={tx.status} />
          {tx.status === 'AMOUNT_MISMATCH' && <Alert tone="warning" title="Số tiền không khớp hóa đơn">Hóa đơn {tx.invoice} cần <strong><Money value={tx.expected} /></strong>, khách chuyển <strong><Money value={tx.amount} /></strong> (thiếu <Money value={tx.expected - tx.amount} />).</Alert>}
          <DescriptionList items={[{ label: 'Thời gian', value: <DateText value={tx.time} mode="datetime" /> }, { label: 'Ngân hàng', value: tx.bank + ' · ****6688' }, { label: 'Nội dung', value: <span className="sb-mono">{tx.content}</span> }, { label: 'Hóa đơn', value: tx.invoice }]} />
          {tx.status === 'UNMATCHED' && <Card title="Hóa đơn có thể khớp" subtitle="Cùng số tiền, chưa thanh toán">
            <div style={{ display: 'flex', justifyContent: 'space-between', fontSize: 13 }}><span><span className="sb-mono">HD-2026-00409</span> · Quán cơm Bà Tư</span><Money value={3480000} strong /></div>
          </Card>}
        </div>
      </SidePanel>}
    </div>
  );
}

Object.assign(window, { LoginScreen, HomeScreen, ProductsScreen, ProductDetailScreen, BankScreen });

})();
