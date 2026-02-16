import discord
from discord.ext import commands
from discord import app_commands
import json
import os
from datetime import datetime

# ===== HOSTING CONFIGURATION =====
# For Replit, Render, Railway, etc.
# Bot token from environment variable
TOKEN = os.environ.get('DISCORD_TOKEN')

if not TOKEN:
    print("❌ ERROR: DISCORD_TOKEN environment variable not set!")
    print("Please add your bot token to the hosting platform's environment variables")
    exit(1)

# Bot setup
intents = discord.Intents.default()
intents.message_content = True
bot = commands.Bot(command_prefix='!', intents=intents)

# Data storage
PRODUCTS_FILE = 'products.json'
ORDERS_FILE = 'orders.json'

def load_data(filename):
    """Load data from JSON file"""
    if os.path.exists(filename):
        with open(filename, 'r') as f:
            return json.load(f)
    return {}

def save_data(filename, data):
    """Save data to JSON file"""
    with open(filename, 'w') as f:
        json.dump(data, f, indent=4)

products = load_data(PRODUCTS_FILE)
orders = load_data(ORDERS_FILE)

if 'order_counter' not in orders:
    orders['order_counter'] = 0
if 'order_list' not in orders:
    orders['order_list'] = []

@bot.event
async def on_ready():
    """Bot startup event"""
    print(f'🎫 {bot.user} Ticket Shop Bot is online!')
    print(f'Bot ID: {bot.user.id}')
    print(f'Loaded {len(products)} products')
    print(f'Total orders: {len(orders.get("order_list", []))}')
    
    try:
        synced = await bot.tree.sync()
        print(f'✅ Synced {len(synced)} slash command(s)')
    except Exception as e:
        print(f'❌ Error syncing commands: {e}')

# Admin Commands

@bot.tree.command(name="addproduct", description="Add a new ticket/product (Admin only)")
@app_commands.describe(
    name="Product name (e.g., 'VIP Concert Ticket')",
    price="Price in USD",
    description="Product description",
    stock="Available quantity",
    image_url="Optional image URL"
)
async def add_product(
    interaction: discord.Interaction, 
    name: str, 
    price: float, 
    description: str,
    stock: int,
    image_url: str = None
):
    """Add a new product"""
    
    if not interaction.user.guild_permissions.administrator:
        await interaction.response.send_message("❌ You need administrator permissions to add products.", ephemeral=True)
        return
    
    product_id = f"PROD_{len(products) + 1}"
    
    products[product_id] = {
        'name': name,
        'price': price,
        'description': description,
        'stock': stock,
        'image_url': image_url,
        'created_at': datetime.now().isoformat(),
        'created_by': interaction.user.id
    }
    
    save_data(PRODUCTS_FILE, products)
    
    embed = discord.Embed(
        title="✅ Product Added",
        description=f"**{name}** has been added to the shop!",
        color=discord.Color.green()
    )
    embed.add_field(name="Price", value=f"${price:.2f}", inline=True)
    embed.add_field(name="Stock", value=f"{stock} available", inline=True)
    embed.add_field(name="Product ID", value=f"`{product_id}`", inline=False)
    
    await interaction.response.send_message(embed=embed)

@bot.tree.command(name="removeproduct", description="Remove a product (Admin only)")
@app_commands.describe(product_id="The product ID to remove")
async def remove_product(interaction: discord.Interaction, product_id: str):
    """Remove a product"""
    
    if not interaction.user.guild_permissions.administrator:
        await interaction.response.send_message("❌ You need administrator permissions.", ephemeral=True)
        return
    
    if product_id not in products:
        await interaction.response.send_message("❌ Product not found.", ephemeral=True)
        return
    
    product_name = products[product_id]['name']
    del products[product_id]
    save_data(PRODUCTS_FILE, products)
    
    await interaction.response.send_message(f"✅ Removed **{product_name}** from the shop.")

@bot.tree.command(name="updatestock", description="Update product stock (Admin only)")
@app_commands.describe(
    product_id="The product ID",
    new_stock="New stock quantity"
)
async def update_stock(interaction: discord.Interaction, product_id: str, new_stock: int):
    """Update product stock"""
    
    if not interaction.user.guild_permissions.administrator:
        await interaction.response.send_message("❌ You need administrator permissions.", ephemeral=True)
        return
    
    if product_id not in products:
        await interaction.response.send_message("❌ Product not found.", ephemeral=True)
        return
    
    products[product_id]['stock'] = new_stock
    save_data(PRODUCTS_FILE, products)
    
    product_name = products[product_id]['name']
    await interaction.response.send_message(f"✅ Updated stock for **{product_name}** to {new_stock}")

# Customer Commands

@bot.tree.command(name="shop", description="Browse available tickets/products")
async def shop(interaction: discord.Interaction):
    """Display all available products"""
    
    if not products:
        await interaction.response.send_message("🛒 The shop is currently empty. Check back later!", ephemeral=True)
        return
    
    embed = discord.Embed(
        title="🎫 Ticket Shop",
        description="Click the buttons below to purchase or contact support!",
        color=discord.Color.blue(),
        timestamp=datetime.now()
    )
    
    for product_id, product in products.items():
        stock_text = f"✅ {product['stock']} in stock" if product['stock'] > 0 else "❌ Sold Out"
        
        embed.add_field(
            name=f"{product['name']} - ${product['price']:.2f}",
            value=f"{product['description']}\n{stock_text}\n**ID:** `{product_id}`",
            inline=False
        )
    
    if products:
        first_product = list(products.values())[0]
        if first_product.get('image_url'):
            embed.set_thumbnail(url=first_product['image_url'])
    
    embed.set_footer(text="Use /buy <product_id> to purchase or click buttons below")
    
    view = ShopView()
    
    await interaction.response.send_message(embed=embed, view=view)

class ShopView(discord.ui.View):
    def __init__(self):
        super().__init__(timeout=None)
    
    @discord.ui.button(label="💳 Buy Ticket", style=discord.ButtonStyle.success, custom_id="buy_button")
    async def buy_button(self, interaction: discord.Interaction, button: discord.ui.Button):
        """Handle buy button click"""
        
        if not products:
            await interaction.response.send_message("❌ No products available.", ephemeral=True)
            return
        
        select = ProductSelect()
        view = discord.ui.View(timeout=60)
        view.add_item(select)
        
        await interaction.response.send_message(
            "🛒 **Select a product to purchase:**",
            view=view,
            ephemeral=True
        )
    
    @discord.ui.button(label="🎧 Customer Service", style=discord.ButtonStyle.primary, custom_id="service_button")
    async def service_button(self, interaction: discord.Interaction, button: discord.ui.Button):
        """Handle customer service button click"""
        
        embed = discord.Embed(
            title="🎧 Customer Service",
            description="How can we help you today?",
            color=discord.Color.blue()
        )
        embed.add_field(
            name="📧 Contact Support",
            value="Our team is here to help!\nResponse time: Within 24 hours",
            inline=False
        )
        embed.add_field(
            name="Common Questions",
            value=(
                "• **Refunds**: Use `/refund <order_id>`\n"
                "• **Order Status**: Use `/myorders`\n"
                "• **Payment Issues**: Contact admin\n"
                "• **Product Info**: Use `/shop`"
            ),
            inline=False
        )
        
        view = ServiceView()
        await interaction.response.send_message(embed=embed, view=view, ephemeral=True)

class ServiceView(discord.ui.View):
    def __init__(self):
        super().__init__(timeout=60)
    
    @discord.ui.button(label="📧 Create Support Ticket", style=discord.ButtonStyle.primary)
    async def create_ticket(self, interaction: discord.Interaction, button: discord.ui.Button):
        """Create a support ticket"""
        modal = SupportTicketModal()
        await interaction.response.send_modal(modal)
    
    @discord.ui.button(label="📋 My Orders", style=discord.ButtonStyle.secondary)
    async def view_orders(self, interaction: discord.Interaction, button: discord.ui.Button):
        """View user's orders"""
        user_orders = [order for order in orders.get('order_list', []) if order['user_id'] == interaction.user.id]
        
        if not user_orders:
            await interaction.response.send_message("📭 You haven't placed any orders yet.", ephemeral=True)
            return
        
        embed = discord.Embed(
            title="📋 Your Orders",
            color=discord.Color.blue()
        )
        
        for order in user_orders[-5:]:
            status_emoji = "✅" if order['status'] == 'completed' else "⏳"
            embed.add_field(
                name=f"{status_emoji} Order #{order['order_id']}",
                value=f"**Product:** {order['product_name']}\n**Price:** ${order['price']:.2f}\n**Status:** {order['status']}\n**Date:** {order['date'][:10]}",
                inline=False
            )
        
        await interaction.response.send_message(embed=embed, ephemeral=True)

class SupportTicketModal(discord.ui.Modal, title="Customer Support"):
    subject = discord.ui.TextInput(
        label="Subject",
        placeholder="Brief description of your issue",
        max_length=100
    )
    
    message = discord.ui.TextInput(
        label="Message",
        style=discord.TextStyle.paragraph,
        placeholder="Please describe your issue in detail...",
        max_length=1000
    )
    
    async def on_submit(self, interaction: discord.Interaction):
        embed = discord.Embed(
            title="🎫 New Support Ticket",
            description=f"**From:** {interaction.user.mention}\n**Subject:** {self.subject.value}",
            color=discord.Color.orange(),
            timestamp=datetime.now()
        )
        embed.add_field(name="Message", value=self.message.value, inline=False)
        embed.set_footer(text=f"User ID: {interaction.user.id}")
        
        await interaction.channel.send(embed=embed)
        
        await interaction.response.send_message(
            "✅ Your support ticket has been submitted! Our team will respond shortly.",
            ephemeral=True
        )

class ProductSelect(discord.ui.Select):
    def __init__(self):
        options = []
        
        for product_id, product in products.items():
            stock_text = f"({product['stock']} left)" if product['stock'] > 0 else "(Sold Out)"
            options.append(
                discord.SelectOption(
                    label=f"{product['name']} - ${product['price']:.2f}",
                    description=f"{product['description'][:50]}... {stock_text}",
                    value=product_id,
                    emoji="🎫"
                )
            )
        
        super().__init__(
            placeholder="Choose a product...",
            min_values=1,
            max_values=1,
            options=options[:25]
        )
    
    async def callback(self, interaction: discord.Interaction):
        product_id = self.values[0]
        product = products[product_id]
        
        if product['stock'] <= 0:
            await interaction.response.send_message("❌ This product is sold out!", ephemeral=True)
            return
        
        embed = discord.Embed(
            title="🛒 Confirm Purchase",
            description=f"**{product['name']}**\n\n{product['description']}",
            color=discord.Color.gold()
        )
        embed.add_field(name="Price", value=f"${product['price']:.2f}", inline=True)
        embed.add_field(name="Stock", value=f"{product['stock']} available", inline=True)
        
        if product.get('image_url'):
            embed.set_thumbnail(url=product['image_url'])
        
        view = PurchaseConfirmView(product_id)
        await interaction.response.send_message(embed=embed, view=view, ephemeral=True)

class PurchaseConfirmView(discord.ui.View):
    def __init__(self, product_id):
        super().__init__(timeout=60)
        self.product_id = product_id
    
    @discord.ui.button(label="✅ Confirm Purchase", style=discord.ButtonStyle.success)
    async def confirm(self, interaction: discord.Interaction, button: discord.ui.Button):
        """Confirm and process purchase"""
        
        product = products.get(self.product_id)
        if not product:
            await interaction.response.send_message("❌ Product not found.", ephemeral=True)
            return
        
        if product['stock'] <= 0:
            await interaction.response.send_message("❌ This product is now sold out!", ephemeral=True)
            return
        
        orders['order_counter'] += 1
        order_id = f"ORD{orders['order_counter']:04d}"
        
        order = {
            'order_id': order_id,
            'product_id': self.product_id,
            'product_name': product['name'],
            'price': product['price'],
            'user_id': interaction.user.id,
            'user_name': str(interaction.user),
            'status': 'completed',
            'date': datetime.now().isoformat()
        }
        
        orders['order_list'].append(order)
        products[self.product_id]['stock'] -= 1
        
        save_data(ORDERS_FILE, orders)
        save_data(PRODUCTS_FILE, products)
        
        embed = discord.Embed(
            title="✅ Purchase Successful!",
            description=f"Thank you for your purchase!",
            color=discord.Color.green(),
            timestamp=datetime.now()
        )
        embed.add_field(name="Order ID", value=f"`{order_id}`", inline=False)
        embed.add_field(name="Product", value=product['name'], inline=True)
        embed.add_field(name="Amount", value=f"${product['price']:.2f}", inline=True)
        embed.set_footer(text="Check your DMs for order details!")
        
        await interaction.response.send_message(embed=embed, ephemeral=True)
        
        try:
            dm_embed = discord.Embed(
                title="🎫 Order Confirmation",
                description=f"Your order has been confirmed!",
                color=discord.Color.blue()
            )
            dm_embed.add_field(name="Order ID", value=order_id, inline=False)
            dm_embed.add_field(name="Product", value=product['name'], inline=True)
            dm_embed.add_field(name="Price", value=f"${product['price']:.2f}", inline=True)
            dm_embed.add_field(
                name="Next Steps",
                value="• Save your order ID for reference\n• Contact support if you have questions\n• Check your email for additional details",
                inline=False
            )
            
            await interaction.user.send(embed=dm_embed)
        except:
            pass
    
    @discord.ui.button(label="❌ Cancel", style=discord.ButtonStyle.danger)
    async def cancel(self, interaction: discord.Interaction, button: discord.ui.Button):
        """Cancel purchase"""
        await interaction.response.send_message("🚫 Purchase cancelled.", ephemeral=True)

@bot.tree.command(name="myorders", description="View your order history")
async def my_orders(interaction: discord.Interaction):
    """View user's orders"""
    
    user_orders = [order for order in orders.get('order_list', []) if order['user_id'] == interaction.user.id]
    
    if not user_orders:
        await interaction.response.send_message("📭 You haven't placed any orders yet.", ephemeral=True)
        return
    
    embed = discord.Embed(
        title="📋 Your Orders",
        description=f"Total orders: {len(user_orders)}",
        color=discord.Color.blue(),
        timestamp=datetime.now()
    )
    
    for order in user_orders[-10:]:
        status_emoji = "✅" if order['status'] == 'completed' else "⏳"
        embed.add_field(
            name=f"{status_emoji} Order #{order['order_id']}",
            value=f"**{order['product_name']}** - ${order['price']:.2f}\nDate: {order['date'][:10]}",
            inline=True
        )
    
    await interaction.response.send_message(embed=embed, ephemeral=True)

@bot.tree.command(name="orders", description="View all orders (Admin only)")
async def view_all_orders(interaction: discord.Interaction):
    """View all orders - admin only"""
    
    if not interaction.user.guild_permissions.administrator:
        await interaction.response.send_message("❌ You need administrator permissions.", ephemeral=True)
        return
    
    order_list = orders.get('order_list', [])
    
    if not order_list:
        await interaction.response.send_message("📭 No orders yet.", ephemeral=True)
        return
    
    embed = discord.Embed(
        title="📊 All Orders",
        description=f"Total orders: {len(order_list)}",
        color=discord.Color.purple()
    )
    
    for order in order_list[-10:]:
        embed.add_field(
            name=f"Order #{order['order_id']}",
            value=f"**User:** {order['user_name']}\n**Product:** {order['product_name']}\n**Price:** ${order['price']:.2f}",
            inline=True
        )
    
    await interaction.response.send_message(embed=embed, ephemeral=True)

@bot.tree.command(name="help", description="Show all available commands")
async def help_command(interaction: discord.Interaction):
    """Display help information"""
    
    embed = discord.Embed(
        title="🎫 Ticket Shop Bot - Help",
        description="Welcome to the Ticket Shop! Here are all available commands:",
        color=discord.Color.blue()
    )
    
    embed.add_field(
        name="🛒 Customer Commands",
        value=(
            "`/shop` - Browse and purchase tickets\n"
            "`/myorders` - View your order history\n"
            "**Buttons:**\n"
            "• 💳 Buy Ticket - Purchase products\n"
            "• 🎧 Customer Service - Get support"
        ),
        inline=False
    )
    
    embed.add_field(
        name="⚙️ Admin Commands",
        value=(
            "`/addproduct` - Add new product to shop\n"
            "`/removeproduct` - Remove a product\n"
            "`/updatestock` - Update product stock\n"
            "`/orders` - View all orders"
        ),
        inline=False
    )
    
    embed.set_footer(text="Click the buttons in /shop to get started!")
    
    await interaction.response.send_message(embed=embed, ephemeral=True)

# Run the bot
print("🚀 Starting bot...")
print(f"📝 Token configured: {'Yes' if TOKEN else 'No'}")

try:
    bot.run(TOKEN)
except Exception as e:
    print(f"❌ Error starting bot: {e}")
    print("Make sure DISCORD_TOKEN environment variable is set correctly!")
