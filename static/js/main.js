document.addEventListener('DOMContentLoaded', function() {
    
    // 1. Sidebar toggle for mobile
    const toggleBtn = document.querySelector('.sidebar-toggle');
    const sidebar = document.querySelector('.sidebar');
    
    if (toggleBtn && sidebar) {
        toggleBtn.addEventListener('click', function() {
            sidebar.classList.toggle('open');
            if (sidebar.classList.contains('open')) {
                toggleBtn.innerHTML = '✕';
            } else {
                toggleBtn.innerHTML = '☰';
            }
        });
    }

    // 2. Modals management
    const modalTriggers = document.querySelectorAll('[data-toggle="modal"]');
    const modalCloses = document.querySelectorAll('[data-close="modal"]');
    const backdrops = document.querySelectorAll('.modal-backdrop');

    modalTriggers.forEach(trigger => {
        trigger.addEventListener('click', function(e) {
            e.preventDefault();
            const targetId = this.getAttribute('data-target');
            const modal = document.querySelector(targetId);
            if (modal) {
                modal.classList.add('show');
                
                // If it's a "ticket update" modal, pre-fill some fields if possible
                const ticketId = this.getAttribute('data-ticket-id');
                const ticketEq = this.getAttribute('data-ticket-eq');
                const ticketStatus = this.getAttribute('data-ticket-status');
                const ticketDesc = this.getAttribute('data-ticket-desc');
                
                if (ticketId) {
                    const idInput = modal.querySelector('input[name="ticket_id"]');
                    if (idInput) idInput.value = ticketId;
                    
                    // Set action url dynamically
                    const form = modal.querySelector('form');
                    if (form) {
                        form.action = `/tickets/update/${ticketId}`;
                    }
                }
                
                if (ticketEq) {
                    const eqTitle = modal.querySelector('.modal-ticket-eq');
                    if (eqTitle) eqTitle.textContent = ticketEq;
                }

                if (ticketStatus) {
                    const statusSelect = modal.querySelector('select[name="status"]');
                    if (statusSelect) statusSelect.value = ticketStatus;
                }

                // If it's warehouse transaction modal
                const itemId = this.getAttribute('data-item-id');
                const itemName = this.getAttribute('data-item-name');
                if (itemId) {
                    const itemIdInput = modal.querySelector('input[name="item_id"]');
                    if (itemIdInput) itemIdInput.value = itemId;
                    
                    const itemNameSpan = modal.querySelector('.modal-item-name');
                    if (itemNameSpan) itemNameSpan.textContent = itemName;
                }

                // If it's asset update modal
                const assetId = this.getAttribute('data-asset-id');
                const assetName = this.getAttribute('data-asset-name');
                const assetStatus = this.getAttribute('data-asset-status');
                if (assetId) {
                    const assetIdInput = modal.querySelector('input[name="asset_id"]');
                    if (assetIdInput) assetIdInput.value = assetId;

                    const userIdInput = modal.querySelector('input[name="user_id"]');
                    if (userIdInput) userIdInput.value = assetId;

                    const assetNameSpan = modal.querySelector('.modal-asset-name');
                    if (assetNameSpan) assetNameSpan.textContent = assetName;

                    const roleSelect = modal.querySelector('select[name="role"]');
                    if (roleSelect && assetStatus) roleSelect.value = assetStatus;

                    const deptId = this.getAttribute('data-department-id');
                    const deptSelect = modal.querySelector('select[name="department_id"]');
                    if (deptSelect && deptId !== null) deptSelect.value = deptId || '';

                    const userRole = this.getAttribute('data-user-role');
                    const helper = modal.querySelector('[data-superadmin-note]');
                    if (helper) {
                        if (userRole === 'admin') {
                            helper.style.display = 'block';
                        } else {
                            helper.style.display = 'none';
                        }
                    }
                }

                // If it's edit clothing sizes modal
                const wSz = this.getAttribute('data-w-sz');
                const wDt = this.getAttribute('data-w-dt');
                const sSz = this.getAttribute('data-s-sz');
                const sDt = this.getAttribute('data-s-dt');
                const shSz = this.getAttribute('data-sh-sz');
                const shDt = this.getAttribute('data-sh-dt');
                
                if (wSz !== null && wSz !== undefined) {
                    const idInput = modal.querySelector('input[name="employee_id"]');
                    if (idInput) idInput.value = assetId; // assetId contains employee id in this context
                    
                    const nameSpan = modal.querySelector('.modal-asset-name');
                    if (nameSpan) nameSpan.textContent = assetName;
                    
                    const wSizeInp = modal.querySelector('#wSize');
                    if (wSizeInp) wSizeInp.value = wSz;
                    const wDateInp = modal.querySelector('#wDate');
                    if (wDateInp) wDateInp.value = wDt;

                    const sSizeInp = modal.querySelector('#sSize');
                    if (sSizeInp) sSizeInp.value = sSz;
                    const sDateInp = modal.querySelector('#sDate');
                    if (sDateInp) sDateInp.value = sDt;

                    const shSizeInp = modal.querySelector('#shSize');
                    if (shSizeInp) shSizeInp.value = shSz;
                    const shDateInp = modal.querySelector('#shDate');
                    if (shDateInp) shDateInp.value = shDt;
                }
            }
        });
    });

    modalCloses.forEach(close => {
        close.addEventListener('click', function() {
            const modal = this.closest('.modal-backdrop');
            if (modal) modal.classList.remove('show');
        });
    });

    backdrops.forEach(backdrop => {
        backdrop.addEventListener('click', function(e) {
            if (e.target === this) {
                this.classList.remove('show');
            }
        });
    });

    // 3. Tab switching (used in reports and other tabbed interfaces)
    const tabBtns = document.querySelectorAll('.tab-btn');
    const tabContents = document.querySelectorAll('.tab-content');

    tabBtns.forEach(btn => {
        btn.addEventListener('click', function() {
            const targetTab = this.getAttribute('data-tab');
            
            tabBtns.forEach(b => b.classList.remove('active'));
            tabContents.forEach(c => c.classList.remove('active'));
            
            this.classList.add('active');
            const activeContent = document.getElementById(targetTab);
            if (activeContent) activeContent.classList.add('active');
        });
    });

    // 4. Client-side Search and Filtering for tables
    const tableSearchInputs = document.querySelectorAll('[data-filter-table]');
    tableSearchInputs.forEach(input => {
        input.addEventListener('keyup', function() {
            const query = this.value.toLowerCase();
            const targetTableId = this.getAttribute('data-filter-table');
            const table = document.getElementById(targetTableId);
            if (!table) return;
            
            const rows = table.querySelectorAll('tbody tr');
            rows.forEach(row => {
                const cells = row.querySelectorAll('td');
                let found = false;
                cells.forEach(cell => {
                    if (cell.textContent.toLowerCase().includes(query)) {
                        found = true;
                    }
                });
                if (found) {
                    row.style.display = '';
                } else {
                    row.style.display = 'none';
                }
            });
        });
    });

    // 5. Auto dismiss alert messages after 5 seconds
    const alerts = document.querySelectorAll('.alert');
    alerts.forEach(alert => {
        setTimeout(() => {
            alert.style.transition = 'opacity 0.5s ease';
            alert.style.opacity = '0';
            setTimeout(() => alert.remove(), 500);
        }, 5000);
    });
});
