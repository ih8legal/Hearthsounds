package io.github.ih8legal.hearthsounds.ui

import io.github.ih8legal.hearthsounds.resources.*
import org.jetbrains.compose.resources.DrawableResource
import org.jetbrains.compose.resources.StringResource
import org.jetbrains.compose.resources.painterResource
import org.jetbrains.compose.resources.pluralStringResource
import org.jetbrains.compose.resources.stringResource
import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.aspectRatio
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.remember
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.geometry.Rect
import androidx.compose.ui.graphics.graphicsLayer
import androidx.compose.ui.layout.ContentScale
import androidx.compose.ui.layout.LayoutCoordinates
import androidx.compose.ui.layout.onGloballyPositioned
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.semantics.clearAndSetSemantics
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.text.AnnotatedString
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.fromHtml
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.Dp
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import coil3.compose.AsyncImage
import io.github.ih8legal.hearthsounds.art.artRequest
import io.github.ih8legal.hearthsounds.cards.CardBox
import io.github.ih8legal.hearthsounds.data.Card
import io.github.ih8legal.hearthsounds.data.CardIndex
import io.github.ih8legal.hearthsounds.data.Stat

/**
 * A card in the library, as it is in the game.
 *
 * @param onClick gets the card's place on the whole screen
 * @param isGone if it can be seen somewhere else at the moment
 */
@Composable
fun WholeCardTile(
    card: Card,
    index: CardIndex,
    onClick: (Rect?) -> Unit,
    enabled: Boolean = true,
    isGone: () -> Boolean = { false },
) {
    val place = remember { Place() }
    WholeCardImage(
        card,
        index,
        Modifier
            .fillMaxWidth()
            .aspectRatio(CardBox.RATIO)
            .onGloballyPositioned { place.of = it }
            .graphicsLayer { alpha = if (isGone()) 0f else 1f }
            .clip(RoundedCornerShape(16.dp))
            .clickable(enabled, role = Role.Button) { onClick(place.of?.place()) },
    )
}

/** Remembers where something is, for when someone asks. */
private class Place {
    var of: LayoutCoordinates? = null
}

/**
 * A card in the library, as its art with its name.
 *
 * @param stat the number to show next to the name
 */
@Composable
fun CardTile(
    card: Card,
    art: String,
    stat: Stat,
    onClick: () -> Unit,
    enabled: Boolean = true,
) {
    Surface(onClick = onClick, enabled = enabled, shape = RoundedCornerShape(16.dp), color = extraColors.card) {
        Column {
            Art(art, Modifier.fillMaxWidth().aspectRatio(1f))
            Row(
                Modifier.fillMaxWidth().heightIn(min = 52.dp).padding(start = 12.dp, end = 10.dp, top = 6.dp, bottom = 6.dp),
                horizontalArrangement = Arrangement.spacedBy(6.dp),
                verticalAlignment = Alignment.CenterVertically,
            ) {
                CardName(card.name, Modifier.weight(1f), lines = 2)
                StatBadge(card, stat)
            }
        }
    }
}

/**
 * A card in the library, as a line in a list. With [details] it says what the card does.
 *
 * @param onClick gets the place of its art on the whole screen
 */
@Composable
fun CardRow(
    card: Card,
    art: String,
    stat: Stat,
    details: Boolean,
    onClick: (Rect?) -> Unit,
) {
    val place = remember { Place() }
    Surface(onClick = { onClick(place.of?.place()) }, shape = RoundedCornerShape(12.dp), color = extraColors.card) {
        Row(
            Modifier.fillMaxWidth().heightIn(min = 60.dp).padding(start = 6.dp, end = 14.dp),
            horizontalArrangement = Arrangement.spacedBy(14.dp),
            verticalAlignment = Alignment.CenterVertically,
        ) {
            Art(art, Modifier.size(48.dp).onGloballyPositioned { place.of = it }.clip(RoundedCornerShape(8.dp)), thumbnail = true)
            Column(Modifier.weight(1f).padding(vertical = 6.dp)) {
                CardName(card.name, Modifier, lines = 1)
                val text = card.plainText
                if (details && text != null) {
                    Text(
                        cardText(text),
                        style = MaterialTheme.typography.bodyMedium,
                        color = MaterialTheme.colorScheme.onSurfaceVariant,
                        maxLines = 2,
                        overflow = TextOverflow.Ellipsis,
                    )
                }
            }
            StatBadge(card, stat)
        }
    }
}

@Composable
private fun CardName(
    name: String,
    modifier: Modifier,
    lines: Int,
) {
    Text(
        name,
        modifier,
        fontSize = 16.sp,
        lineHeight = 20.sp,
        fontWeight = FontWeight.Medium,
        maxLines = lines,
        overflow = TextOverflow.Ellipsis,
    )
}

/** What a card does, with its bold and italic words. */
@Composable
fun cardText(text: String): AnnotatedString = remember(text) { AnnotatedString.fromHtml(text) }

/** The art is decoration here: the card's name is always next to it. */
@Composable
fun Art(
    url: String,
    modifier: Modifier,
    thumbnail: Boolean = false,
) {
    AsyncImage(
        model = artRequest(LocalContext.current, url, thumbnail),
        contentDescription = null,
        modifier = modifier.background(MaterialTheme.colorScheme.surfaceVariant),
        contentScale = ContentScale.Crop,
    )
}

/** A kind of number that can be on a card. */
enum class NumberKind(
    val label: StringResource,
    val description: StringResource,
) {
    MANA(Res.string.mana, Res.string.costs_mana),
    ATTACK(Res.string.attack, Res.string.has_attack),
    HEALTH(Res.string.health, Res.string.has_health),
    DURABILITY(Res.string.durability, Res.string.has_durability),
    ARMOR(Res.string.armor, Res.string.has_armor),
}

/** What a card costs. */
fun Card.mana(): Pair<NumberKind, Int>? = cost?.let { NumberKind.MANA to it }

/** How hard it hits. */
fun Card.strength(): Pair<NumberKind, Int>? = attack?.let { NumberKind.ATTACK to it }

/** How much it can take: health, or what weapons, locations and heroes have instead. */
fun Card.endurance(): Pair<NumberKind, Int>? =
    when (type) {
        "WEAPON", "LOCATION" -> health?.let { NumberKind.DURABILITY to it }
        "HERO" -> armor?.let { NumberKind.ARMOR to it }
        else -> health?.let { NumberKind.HEALTH to it }
    }

/** The number that the cards are sorted by. */
@Composable
private fun StatBadge(
    card: Card,
    stat: Stat,
) {
    val number =
        when (stat) {
            Stat.MANA -> card.mana()
            Stat.ATTACK -> card.strength()
            Stat.HEALTH -> card.endurance().takeIf { card.health != null }
        }
    if (number != null) NumberBadge(number)
}

@Composable
fun NumberBadge(
    number: Pair<NumberKind, Int>,
    modifier: Modifier = Modifier,
    size: Dp = 30.dp,
) {
    val (kind, value) = number
    val (color, onColor) =
        when (kind) {
            NumberKind.MANA -> extraColors.mana to extraColors.onMana
            NumberKind.ATTACK -> extraColors.gold to extraColors.onGold
            NumberKind.HEALTH -> extraColors.health to extraColors.onHealth
            NumberKind.DURABILITY, NumberKind.ARMOR -> extraColors.armor to extraColors.onArmor
        }
    val description = stringResource(kind.description, value)
    Box(
        modifier
            .size(size)
            .background(color, CircleShape)
            .clearAndSetSemantics { contentDescription = description },
        contentAlignment = Alignment.Center,
    ) {
        Text(
            value.toString(),
            color = onColor,
            fontSize = 16.sp,
            fontWeight = FontWeight.SemiBold,
            maxLines = 1,
        )
    }
}
