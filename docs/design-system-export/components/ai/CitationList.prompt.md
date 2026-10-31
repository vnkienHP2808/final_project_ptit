Legal citations: inline numbered refs in the answer + a list of source documents that open the quoted text in a SidePanel.

```jsx
<p>Sữa tươi thuộc nhóm được giảm còn 8% <CitationRef n={1} onClick={() => open(c1)} />.</p>
<CitationList onOpen={open} citations={[{ n:1, document:'Nghị định 174/2025/NĐ-CP', location:'Điều 1, khoản 1', validity:'Còn hiệu lực' }]} />
```
- Citations are blue (information), never cyan; they point at law, not at AI.
