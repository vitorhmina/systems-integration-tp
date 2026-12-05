import { List, ListItem, ListItemIcon, ListItemText } from "@mui/material";
import PublicIcon from '@mui/icons-material/Public';
import LiquorIcon from '@mui/icons-material/Liquor';
import StarIcon from '@mui/icons-material/Star';
import PlaceIcon from '@mui/icons-material/Place';
import React from "react";
import { Marker, Popup } from 'react-leaflet';
import { icon as leafletIcon } from "leaflet";
import markerIcon from "leaflet/dist/images/marker-icon.png";
import markerIcon2x from "leaflet/dist/images/marker-icon-2x.png";
import markerShadow from "leaflet/dist/images/marker-shadow.png";

// Leaflet's default icon paths break when bundled, so the images are imported explicitly
const MARKER_ICON = leafletIcon({
    iconUrl: markerIcon,
    iconRetinaUrl: markerIcon2x,
    shadowUrl: markerShadow,
    iconSize: [25, 41],
    iconAnchor: [12, 41],
    popupAnchor: [1, -34],
    shadowSize: [41, 41],
});

export function ObjectMarker({ province }) {
    const { name, country, latitude, longitude, wines, average_points } = province;

    const rows = [
        { label: "Country", value: country, Icon: PublicIcon },
        { label: "Wines reviewed", value: wines, Icon: LiquorIcon },
        { label: "Average points", value: average_points ?? "–", Icon: StarIcon },
        { label: "Coordinates", value: `${latitude.toFixed(4)}, ${longitude.toFixed(4)}`, Icon: PlaceIcon },
    ];

    return (
        // Leaflet takes [latitude, longitude]
        <Marker position={[latitude, longitude]} icon={MARKER_ICON}>
            <Popup>
                <List dense={true}>
                    <ListItem>
                        <ListItemText primary={name} primaryTypographyProps={{ fontWeight: "bold" }} />
                    </ListItem>
                    {rows.map(({ label, value, Icon }) => (
                        <ListItem key={label}>
                            <ListItemIcon>
                                <Icon style={{ color: "black" }} />
                            </ListItemIcon>
                            <ListItemText primary={value} secondary={label} />
                        </ListItem>
                    ))}
                </List>
            </Popup>
        </Marker>
    );
}
