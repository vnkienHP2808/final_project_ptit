(() => {
const { Sidebar, TopBar, Breadcrumbs, Button, IconButton, Input, StateView, Toast, ToastStack, Card } = window.SmallBizManagerDesignSystem_43da45;
const D = window.SB_DATA;
const ALL = ['OWNER', 'ACCOUNTANT', 'SALES_STAFF', 'WAREHOUSE_STAFF', 'HR_STAFF', 'ADMIN'];
// Role lists follow shared/constants/menu.constant.ts in the SmallBiz frontend.
const SECTIONS = [
  { items: [{ key: 'home', label: 'Trang chủ', icon: 'home' }, { key: 'assistant', label: 'Trợ lý thuế & kế toán', icon: 'robot', ai: true, roles: ['OWNER', 'ACCOUNTANT', 'WAREHOUSE_STAFF'] }] },
  { title: 'Bán hàng', items: [{ key: 'invoices', label: 'Hóa đơn bán hàng', icon: 'shopping-cart', roles: ['SALES_STAFF', 'OWNER'] }, { key: 'customers', label: 'Khách hàng', icon: 'contacts', roles: ['SALES_STAFF', 'OWNER'] }] },
  { title: 'Kho & mua hàng', items: [{ key: 'products', label: 'Sản phẩm', icon: 'shopping', roles: ['WAREHOUSE_STAFF', 'ACCOUNTANT', 'OWNER'] }, { key: 'purchase', label: 'Phiếu nhập hàng', icon: 'inbox', roles: ['WAREHOUSE_STAFF', 'ACCOUNTANT', 'OWNER'] }, { key: 'stocktakes', label: 'Kiểm kê kho', icon: 'audit', count: 2, roles: ['WAREHOUSE_STAFF', 'OWNER'] }, { key: 'suppliers', label: 'Nhà cung cấp', icon: 'shop', roles: ['WAREHOUSE_STAFF', 'ACCOUNTANT', 'OWNER'] }] },
  { title: 'Tài chính & thuế', items: [{ key: 'bank', label: 'Đối soát ngân hàng', icon: 'bank', count: 3, roles: ['ACCOUNTANT', 'OWNER'] }, { key: 'vat', label: 'Mức thuế VAT', icon: 'percentage', roles: ['ACCOUNTANT', 'WAREHOUSE_STAFF', 'OWNER'] }, { key: 'salary-rules', label: 'Quy tắc lương', icon: 'calculator', roles: ['ACCOUNTANT', 'OWNER'] }] },
  { title: 'Nhân sự', items: [{ key: 'employees', label: 'Nhân viên', icon: 'team', roles: ['HR_STAFF', 'OWNER'] }, { key: 'attendance', label: 'Chấm công', icon: 'calendar', roles: ['ACCOUNTANT', 'OWNER'] }, { key: 'leave', label: 'Nghỉ phép', icon: 'file-text' }] },
  { title: 'Hệ thống', items: [{ key: 'company', label: 'Doanh nghiệp', icon: 'shop', roles: ['ADMIN', 'OWNER'] }, { key: 'users', label: 'Tài khoản', icon: 'user', roles: ['ADMIN', 'OWNER', 'HR_STAFF'] }] }
];
const ITEMS = SECTIONS.flatMap((s) => s.items.map((i) => ({ ...i, section: s.title })));
const allowed = (key, role) => { const it = ITEMS.find((i) => i.key === (key === 'product' ? 'products' : key)); return !it || !it.roles || it.roles.includes(role); };

function App() {
  const saved = JSON.parse(localStorage.getItem('sb-kit-state') || '{}');
  const [authed, setAuthed] = React.useState(saved.authed ?? true);
  const [role, setRole] = React.useState(saved.role || 'ACCOUNTANT');
  const [route, setRoute] = React.useState(saved.route || 'home');
  const [pid, setPid] = React.useState(saved.pid || 102);
  const [aiOpen, setAiOpen] = React.useState(false);
  const [source, setSource] = React.useState(null);
  const [menu, setMenu] = React.useState(false);
  const [collapsed, setCollapsed] = React.useState(false);
  const [toasts, setToasts] = React.useState([]);
  const [theme, setTheme] = React.useState(window.SB_FORCE_THEME || localStorage.getItem('sb-kit-theme') || 'light');
  React.useEffect(() => { document.documentElement.dataset.theme = theme; if (!window.SB_FORCE_THEME) localStorage.setItem('sb-kit-theme', theme); }, [theme]);
  React.useEffect(() => localStorage.setItem('sb-kit-state', JSON.stringify({ authed, role, route, pid })), [authed, role, route, pid]);
  const toast = (t) => { const id = Date.now(); setToasts((ts) => [...ts, { ...t, id }]); setTimeout(() => setToasts((ts) => ts.filter((x) => x.id !== id)), 4000); };
  const go = (r, id) => { setRoute(r); if (id) setPid(id); setMenu(false); };
  const user = D.users[role];
  if (!authed) return <LoginScreen onLogin={() => { setAuthed(true); toast({ tone: 'success', title: 'Đăng nhập thành công' }); }} />;

  const product = route === 'product' ? D.products.find((p) => p.id === pid) : null;
  const navKey = route === 'product' ? 'products' : route;
  const item = ITEMS.find((i) => i.key === navKey);
  const crumbs = route === 'product' ? [{ label: 'Kho & mua hàng' }, { label: 'Sản phẩm', onClick: () => go('products') }, { label: product.name }] : [item && item.section ? { label: item.section } : null, { label: item ? item.label : 'Trang chủ' }].filter(Boolean);
  const canWriteProducts = ['WAREHOUSE_STAFF', 'OWNER'].includes(role);

  let page;
  if (!allowed(route, role)) page = <Card><StateView kind="permission" description={'Trang này dành cho ' + (item.roles || []).map((r) => D.users[r] ? D.users[r].role : r).join(', ') + '. Liên hệ quản trị viên nếu cho rằng đây là nhầm lẫn.'} actions={<Button variant="primary" onClick={() => go('home')}>Về trang chủ</Button>} /></Card>;
  else if (route === 'home') page = <HomeScreen go={go} user={user} openAI={() => setAiOpen(true)} />;
  else if (route === 'products') page = <ProductsScreen go={go} canWrite={canWriteProducts} />;
  else if (route === 'product') page = <ProductDetailScreen id={pid} aiOpen={aiOpen} openAI={() => setAiOpen(true)} canWrite={canWriteProducts} toast={toast} />;
  else if (route === 'bank') page = <BankScreen toast={toast} />;
  else page = <Card><StateView kind="empty" icon="appstore" title={item ? item.label : 'Màn hình'} description="Màn hình này không nằm trong bộ UI kit. Xem Trang chủ, Sản phẩm, Đối soát ngân hàng và Trợ lý." actions={<Button onClick={() => go('products')}>Mở Sản phẩm</Button>} /></Card>;

  return (
    <div style={{ display: 'flex', height: '100%', overflow: 'hidden' }}>
      <Sidebar sections={SECTIONS} activeKey={navKey} onNavigate={(k) => go(k)} role={role} collapsed={collapsed} onToggleCollapse={() => setCollapsed((c) => !c)} logoSrc="../../assets/smallbiz-mark.png" workspaceName={D.company.name} />
      <div style={{ flex: 1, minWidth: 0, display: 'flex', flexDirection: 'column', position: 'relative' }}>
        <TopBar title={<Breadcrumbs items={crumbs} />}
          search={<Input size="sm" icon="search" placeholder="Tìm sản phẩm, hóa đơn, khách hàng…" />}
          actions={<><IconButton icon="bulb" label={theme === 'dark' ? 'Giao diện sáng' : 'Giao diện tối'} onClick={() => setTheme((t) => (t === 'dark' ? 'light' : 'dark'))} /><IconButton icon="bell" label="Thông báo" />{route !== 'assistant' && allowed('assistant', role) && <Button variant={aiOpen ? 'subtle' : 'ai'} size="sm" icon="robot" onClick={() => setAiOpen((o) => !o)}>Trợ lý</Button>}</>}
          user={user} onUserClick={() => setMenu((m) => !m)} />
        {menu && (
          <div style={{ position: 'absolute', right: 16, top: 52, zIndex: 50, width: 240, background: 'var(--surface-card)', border: '1px solid var(--border-default)', borderRadius: 10, boxShadow: 'var(--shadow-lg)', padding: 6 }}>
            <div style={{ font: 'var(--type-label)', color: 'var(--text-muted)', padding: '8px 10px 6px' }}>Xem với vai trò (mô phỏng)</div>
            {['OWNER', 'ACCOUNTANT', 'SALES_STAFF', 'WAREHOUSE_STAFF'].map((r) => <button key={r} type="button" className="sb-navitem" style={{ color: r === role ? 'var(--blue-700)' : 'var(--text-body)', background: r === role ? 'var(--blue-50)' : undefined, height: 34 }} onClick={() => { setRole(r); setMenu(false); }}>{D.users[r].role}<span style={{ marginLeft: 'auto', fontSize: 11, color: 'var(--text-muted)', fontWeight: 400 }}>{D.users[r].name.split(' ').slice(-1)}</span></button>)}
            <div style={{ height: 1, background: 'var(--border-subtle)', margin: '6px 0' }} />
            <button type="button" className="sb-navitem" style={{ color: 'var(--red-700)', height: 34 }} onClick={() => { setAuthed(false); setMenu(false); }}>Đăng xuất</button>
          </div>
        )}
        <div style={{ flex: 1, minHeight: 0, display: 'flex' }}>
          <main style={{ flex: 1, minWidth: 0, overflow: route === 'assistant' ? 'hidden' : 'auto', padding: route === 'assistant' ? 0 : 'var(--layout-page-pad)' }}>
            {route === 'assistant' && allowed('assistant', role) ? <AssistantScreen onCite={setSource} /> : <div style={{ maxWidth: 'var(--layout-content-max)', margin: '0 auto' }}>{page}</div>}
          </main>
          {aiOpen && route !== 'assistant' && <ContextualAIPanel product={product} onClose={() => setAiOpen(false)} onExpand={() => { setAiOpen(false); go('assistant'); }} onCite={setSource} onApplySuggestion={() => toast({ tone: 'info', title: 'Mở form sửa sản phẩm', description: 'Mức thuế đề xuất: 8% — Giảm thuế GTGT. Lưu để áp dụng.' })} />}
        </div>
      </div>
      <SourcePanel source={source} onClose={() => setSource(null)} />
      <ToastStack>{toasts.map((t) => <Toast key={t.id} {...t} onClose={() => setToasts((ts) => ts.filter((x) => x.id !== t.id))} />)}</ToastStack>
    </div>
  );
}
window.SBApp = App;
})();
